"""Score candidate continuations with one shared prompt prefill.

The KV cache is deep-copied per candidate, following Manav's source procedure.
GPU equivalence against the full-forward scorer must pass before the new run.
"""
import copy
import math
import time

from .core import compress, normalize, replay_ids
from .hf import HFBackend


class CachedHFBackend(HFBackend):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.metadata.update(
            scorer_id="rq3_hf_cached_candidate_tokens_v1",
            model_dtype=str(self.model.dtype),
            attention_implementation=getattr(self.model.config, "_attn_implementation", None),
        )

    def score_tokens(self, prompt_ids, candidate_token_ids):
        torch = self.torch
        if not prompt_ids or not candidate_token_ids or any(not c for c in candidate_token_ids):
            raise ValueError("Prompt and candidate sequences must be nonempty")
        if len(prompt_ids) + max(map(len, candidate_token_ids)) - 1 > self.model.config.max_position_embeddings:
            raise ValueError("Scoring context exceeds model limit")
        inputs = torch.tensor([prompt_ids], device=self.model.device)
        scores = []
        with torch.inference_mode():
            prefix = self.model(input_ids=inputs, attention_mask=torch.ones_like(inputs),
                                use_cache=True, logits_to_keep=1)
            first = prefix.logits[0, -1].float().log_softmax(-1)
            for candidate in candidate_token_ids:
                value = first[candidate[0]].item()
                if len(candidate) > 1:
                    branch = copy.deepcopy(prefix.past_key_values)
                    tail_ids = torch.tensor([candidate[:-1]], device=self.model.device)
                    mask = torch.tensor([[1] * (len(prompt_ids) + len(candidate) - 1)],
                                        device=self.model.device)
                    tail = self.model(input_ids=tail_ids, attention_mask=mask,
                                      past_key_values=branch, use_cache=True,
                                      logits_to_keep=len(candidate) - 1)
                    logits = tail.logits[0].float()
                    if logits.shape[0] != len(candidate) - 1:
                        raise RuntimeError("Unexpected cached continuation logits")
                    targets = torch.tensor(candidate[1:], device=logits.device).unsqueeze(-1)
                    value += logits.log_softmax(-1).gather(-1, targets).sum().item()
                    del tail, branch, tail_ids, mask, logits, targets
                scores.append(value)
        return scores

    def verify_full_forward(self, snapshot, probability_atol=1e-4):
        """Compare normalized distributions on four actual intervention prompts.

        This is same-revision/current-stack implementation equivalence; it does
        not establish parity with Manav's historical Transformers 5.20.2 run.
        """
        filler = self.encode(".")
        if len(filler) != 1:
            raise ValueError("Expected a single-token filler")
        trace = snapshot["trace_ids"]
        cases = [
            ("no_trace", [], "natural"),
            ("original", trace, "natural"),
            ("half_beginning", compress(trace, "truncate", .5), "natural"),
            ("half_end_padded", compress(trace, "truncate_end", .5), "padded"),
        ]
        comparisons = []
        for name, ids, control in cases:
            prompt = replay_ids(snapshot, ids, control, filler[0])
            start = time.perf_counter()
            full_scores = HFBackend.score_tokens(self, prompt, snapshot["candidate_token_ids"])
            full = normalize(full_scores)
            full_seconds = time.perf_counter() - start
            start = time.perf_counter()
            cached_scores = self.score_tokens(prompt, snapshot["candidate_token_ids"])
            cached = normalize(cached_scores)
            cached_seconds = time.perf_counter() - start
            max_prob_error = max(abs(math.exp(a) - math.exp(b)) for a, b in zip(full, cached))
            max_logp_error = max(abs(a - b) for a, b in zip(full, cached))
            top_matches = max(range(len(full)), key=full.__getitem__) == max(range(len(cached)), key=cached.__getitem__)
            passed = max_prob_error <= probability_atol and top_matches
            comparisons.append(dict(condition=name, max_probability_error=max_prob_error,
                                    max_normalized_logp_error=max_logp_error,
                                    top_tool_matches=top_matches, passed=passed,
                                    prompt_tokens=len(prompt), full_scores=full_scores, cached_scores=cached_scores,
                                    full_normalized_logp=full, cached_normalized_logp=cached,
                                    candidate_tools=snapshot["candidate_tools"],
                                    full_forward_seconds=full_seconds, cached_seconds=cached_seconds))
            print(f"Cache parity {name}: probability error={max_prob_error:.6g}; top match={top_matches}; passed={passed}",
                  flush=True)
        return dict(schema="rq3.cache-parity.v1", snapshot_id=snapshot["snapshot_id"],
                    probability_atol=probability_atol, passed=all(c["passed"] for c in comparisons),
                    scope="same model/revision/current stack; not historical RQ2 parity",
                    comparisons=comparisons, backend=self.metadata)


def create_backend(model, revision):
    return CachedHFBackend(model, revision)


def create_fp32_backend(model, revision):
    """Opt-in diagnostic: same weights/revision, FP32 arithmetic, no TF32 speedup.

    This does not replace the existing BF16 backend or establish historical
    BF16 parity. The unchanged GPU gate must pass before results are accepted.
    """
    import torch
    torch.set_float32_matmul_precision("highest")
    cuda = torch.backends.cuda
    cuda.enable_flash_sdp(False)
    cuda.enable_mem_efficient_sdp(False)
    cuda.enable_cudnn_sdp(False)
    cuda.enable_math_sdp(True)
    backend = CachedHFBackend(model, revision, device_map={"": 0}, torch_dtype=torch.float32)
    backend.metadata.update(scorer_id="rq3_hf_cached_fp32_diagnostic_v1",
                            precision_purpose="FP32/math-SDPA diagnostic, not historical BF16 parity",
                            sdpa_policy="math_only", device_policy="single_GPU_no_offload",
                            float32_matmul_precision=torch.get_float32_matmul_precision())
    print("Diagnostic model dtype:", backend.metadata["model_dtype"], flush=True)
    return backend
