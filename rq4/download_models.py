"""Download the pinned checkpoints into $HF_HOME, then check each model's chat format.

Run as a CPU job (download_models.sbatch), not on the login node. Prints the format
ChatFormat detects for each model and whether it matches what RQ4 expects, so a
template problem shows up here instead of in the GPU job.

  python download_models.py                      # every model in EXPECT
  python download_models.py --model openai/gpt-oss-20b
"""

import argparse
import sys

from common import chat_format, check_template, preset

EXPECT = {  # what the RQ4 code expects to detect (from the model cards and the RQ3 pilot)
    "Qwen/Qwen3-14B": {"native_tools": True, "call_open": '<tool_call>\n{"name": "', "name_close": '"'},
    "Qwen/Qwen3.6-27B": {"native_tools": True, "call_open": "<tool_call>\n<function=", "name_close": ">"},
    "microsoft/Phi-4-reasoning": {"native_tools": False, "keeps_system": False, "think_open": "<think>\n"},
    # Harmony template: tools in the developer message, earlier calls as 'assistant to=functions.NAME'
    "openai/gpt-oss-20b": {"harmony": True, "native_tools": True, "keeps_system": True,
                           "call_open": " to=functions.", "name_close": "<|channel|>"},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", action="append", help="default: every model in EXPECT")
    ap.add_argument("--skip-download", action="store_true")
    args = ap.parse_args()
    models = args.model or list(EXPECT)

    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer

    ok_all = True
    for m in models:
        rev = preset(m).get("revision")
        if not args.skip_download:
            path = snapshot_download(m, revision=rev, ignore_patterns=preset(m).get("download_ignore"))
            print(f"== {m}@{rev}: downloaded to {path}")
        tok = AutoTokenizer.from_pretrained(m, revision=rev)
        got = chat_format(tok).describe()
        bad = {k: (got[k], v) for k, v in EXPECT.get(m, {}).items() if got[k] != v}
        ok_all &= not bad
        print(f"   chat format: {got}")
        for note in check_template(tok):
            print("   NOTE:", note)
        print("   FORMAT OK" if not bad else f"   FORMAT CHECK FAILED (got, expected): {bad}")
    print("ALL FORMATS OK" if ok_all else "SOME FORMATS DIFFER: send this log before running the GPU jobs")
    sys.exit(0 if ok_all else 1)  # non-zero stops GPU jobs submitted with --dependency=afterok


if __name__ == "__main__":
    main()
