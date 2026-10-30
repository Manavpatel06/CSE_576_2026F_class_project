"""Hugging Face generation and teacher-forced tool-name sequence scoring."""
import importlib.metadata
import json

from .core import digest


def tokenizer_fingerprint(tokenizer):
    # Includes merge rules, normalization and added tokens, not just vocabulary.
    return digest({"backend": tokenizer.backend_tokenizer.to_str(), "template": tokenizer.chat_template})


class HFBackend:
    def __init__(self, model="Qwen/Qwen3-14B", revision=None, device_map="auto", torch_dtype="auto"):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(
            model, revision=revision, torch_dtype=torch_dtype, device_map=device_map,
        ).eval()
        self.metadata = {
            "model": model, "requested_revision": revision,
            "resolved_revision": getattr(self.model.config, "_commit_hash", None),
            "tokenizer_fingerprint": tokenizer_fingerprint(self.tokenizer),
            "torch": torch.__version__, "transformers": importlib.metadata.version("transformers"),
            "scorer_id": "rq3_hf_full_forward_candidate_tokens_v2",
        }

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
