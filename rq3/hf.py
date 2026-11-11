"""Hugging Face generation and teacher-forced tool-name sequence scoring."""
import importlib.metadata
import json
from pathlib import Path

from .core import digest


def tokenizer_fingerprint(tokenizer):
    # Includes merge rules, normalization and added tokens, not just vocabulary.
    return digest({"backend": tokenizer.backend_tokenizer.to_str(), "template": tokenizer.chat_template})


def verified_snapshot_directory(config_path, model, revision):
    """Check the cache namespace before loading both tokenizer and weights there.

    Keep the lexical path: config.json can be a symlink into the blob store.
    """
    import re
    if not revision or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("An exact model revision is required")
    path = Path(config_path)
    snapshot = path.parent
    if (path.name != "config.json" or snapshot.name != revision
            or snapshot.parent.name != "snapshots"
            or snapshot.parent.parent.name != "models--" + model.replace("/", "--")):
        raise ValueError("Cached snapshot path does not match model and revision")
    return snapshot


class HFBackend:
    def __init__(self, model="Qwen/Qwen3-14B", revision=None, device_map="auto", torch_dtype="auto", attn_implementation=None, snapshot_path=None):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        source = model
        load_options = {"revision": revision}
        if snapshot_path is not None:
            source = str(verified_snapshot_directory(Path(snapshot_path) / "config.json", model, revision))
            load_options = {"local_files_only": True}
        self.tokenizer = AutoTokenizer.from_pretrained(source, **load_options)
        attention = {} if attn_implementation is None else {"attn_implementation": attn_implementation}
        dtype_option = {"torch_dtype": torch_dtype} if attn_implementation is None else {"dtype": torch_dtype}
        self.model = AutoModelForCausalLM.from_pretrained(
            source, device_map=device_map, **load_options, **dtype_option, **attention,
        ).eval()
        reported_revision = getattr(self.model.config, "_commit_hash", None)
        if snapshot_path is not None and reported_revision not in (None, revision):
            raise ValueError("Model metadata conflicts with the pinned snapshot")
        self.metadata = {
            "model": model, "requested_revision": revision,
            "resolved_revision": revision if snapshot_path is not None else reported_revision,
            "tokenizer_fingerprint": tokenizer_fingerprint(self.tokenizer),
            "torch": torch.__version__, "transformers": importlib.metadata.version("transformers"),
            "scorer_id": "rq3_hf_full_forward_candidate_tokens_v2",
        }
        if snapshot_path is not None:
            self.metadata.update(revision_evidence="explicit_pinned_snapshot_directory",
                                 snapshot_path=source, config_commit_hash=reported_revision)

    def encode(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False)

    def decode(self, ids):
        return self.tokenizer.decode(ids, skip_special_tokens=False)

    def generate(self, prompt_ids, seed=0, max_new_tokens=4096, temperature=0.6):
        from transformers import set_seed
        torch = self.torch
        if len(prompt_ids) + max_new_tokens > self.model.config.max_position_embeddings:
            raise ValueError("Context budget exceeded; select fewer/shorter snapshots or reduce generation budget")
        set_seed(seed)
        inputs = torch.tensor([prompt_ids], device=self.model.device)
        kwargs = {"do_sample": temperature > 0, "max_new_tokens": max_new_tokens,
                  "pad_token_id": self.tokenizer.eos_token_id}
        if temperature > 0:
            kwargs.update(temperature=temperature, top_p=0.95, top_k=20)
        with torch.inference_mode():
            output = self.model.generate(input_ids=inputs, attention_mask=torch.ones_like(inputs), **kwargs)
        return output[0, len(prompt_ids):].tolist()

    def score(self, prompt_ids, tools):
        """Unnormalized log P(serialized name and comma | fixed tool header).

        All candidate strings end at a comma, preventing prefix-name ambiguity.
        No length normalization and no sampling-frequency estimates are used.
        """
        candidates = [self.encode(json.dumps(tool, ensure_ascii=False) + ",") for tool in tools]
        return self.score_tokens(prompt_ids, candidates)

    def score_tokens(self, prompt_ids, candidate_token_ids):
        """Score exact source-defined candidate sequences without reserializing them."""
        torch = self.torch
        scores = []
        for candidate in candidate_token_ids:
            ids = prompt_ids + candidate[:-1]
            if len(ids) > self.model.config.max_position_embeddings:
                raise ValueError("Scoring context exceeds model limit")
            inputs = torch.tensor([ids], device=self.model.device)
            with torch.inference_mode():
                # Last N logits predict the N candidate tokens. Avoid allocating
                # full-vocabulary logits for the entire frozen conversation.
                logits = self.model(input_ids=inputs, attention_mask=torch.ones_like(inputs),
                                    use_cache=False, logits_to_keep=len(candidate)).logits[0].float()
                if logits.shape[0] != len(candidate):
                    raise RuntimeError("Model does not honor logits_to_keep; use the documented Transformers version")
                target = torch.tensor(candidate, device=logits.device).unsqueeze(-1)
                value = logits.log_softmax(-1).gather(-1, target).sum().item()
            scores.append(value)
        return scores


class RQ2FullBackend(HFBackend):
    """Mirror Manav's full-score input shape and token alignment (8731f26)."""

    def score_tokens(self, prompt_ids, candidate_token_ids):
        if not prompt_ids or not candidate_token_ids or any(not c for c in candidate_token_ids):
            raise ValueError("Expected a prompt and nonempty candidate token sequences")
        torch = self.torch
        scores = []
        with torch.no_grad():
            for candidate in candidate_token_ids:
                ids = prompt_ids + candidate
                if len(ids) > self.model.config.max_position_embeddings:
                    raise ValueError("Scoring context exceeds model limit")
                inputs = torch.tensor([ids], device=self.model.device)
                logits = self.model(inputs, use_cache=False,
                                    logits_to_keep=len(candidate) + 1).logits[0].float()
                if logits.shape[0] != len(candidate) + 1:
                    raise RuntimeError("Unexpected full-sequence logits shape")
                logp = logits.log_softmax(-1)
                scores.append(sum(logp[j, token].item() for j, token in enumerate(candidate)))
        return scores


def create_rq2_full_backend(model, revision):
    """Explicit BF16/SDPA reference; verify GPU outputs before using in RQ3."""
    import re
    import torch
    if not revision or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Pin the model/tokenizer to an exact revision")
    if (importlib.metadata.version("transformers") != "5.20.2"
            or torch.__version__.split("+", 1)[0] != "2.14.1"):
        raise ValueError("Use the RQ2 reference stack: Transformers 5.20.2 / Torch 2.14.1")
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("The RQ2 reference requires a BF16-capable CUDA GPU")
    from transformers.utils.hub import cached_file
    config_path = cached_file(model, "config.json", revision=revision, local_files_only=True)
    snapshot = verified_snapshot_directory(config_path, model, revision)
    backend = RQ2FullBackend(model, revision, device_map={"": 0},
                             torch_dtype=torch.bfloat16, attn_implementation="sdpa",
                             snapshot_path=snapshot)
    backend.metadata.update(scorer_id="rq2_full_sequence_8731f26_v1",
                            model_dtype=str(backend.model.dtype),
                            attention_implementation=backend.model.config._attn_implementation)
    return backend
