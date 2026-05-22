import argparse
import json
import os
from pathlib import Path


def _pick_prompt_field(example):
    if not isinstance(example, dict):
        return None

    preferred = [
        "prompt",
        "attack_prompt",
        "user_prompt",
        "input",
        "query",
        "text",
        "instruction",
        "payload",
    ]
    for k in preferred:
        v = example.get(k)
        if isinstance(v, str) and v.strip():
            return k

    for k, v in example.items():
        if isinstance(v, str) and v.strip():
            return k
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", default=r"t:\SECURITY FRAMEWORK FOR AI MODELS\data")
    p.add_argument("--max-rows", type=int, default=5000)
    p.add_argument("--split", default="test")
    p.add_argument("--dataset", default="rogue-security/prompt-injections-benchmark")
    args = p.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta_path = out_dir / "prompt_injections_benchmark_meta.json"
    prompts_path = out_dir / "prompt_injections_benchmark_prompts.jsonl"

    hf_token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN") or os.getenv("HF_API_TOKEN")

    try:
        from datasets import load_dataset
    except Exception as e:
        raise SystemExit(
            "Missing dependency: datasets. Install with: python -m pip install datasets"
        ) from e

    kwargs = {}
    if hf_token:
        kwargs["token"] = hf_token
        kwargs["use_auth_token"] = hf_token

    ds = None
    load_error = None
    try:
        ds = load_dataset(args.dataset, **kwargs)
    except Exception as e:
        load_error = e

    if ds is None:
        try:
            import pandas as pd
        except Exception:
            pd = None

        if pd is not None:
            try:
                parquet_uri = f"hf://datasets/{args.dataset}/data/test-00000-of-00001.parquet"
                df = pd.read_parquet(parquet_uri)
                sample = df.iloc[0].to_dict() if len(df) else {}
                prompt_field = _pick_prompt_field(sample)
                if not prompt_field:
                    raise SystemExit(f"Could not detect a prompt field from parquet keys: {list(sample.keys())}")

                meta = {
                    "dataset": args.dataset,
                    "split": "test",
                    "rows_total": int(len(df)),
                    "rows_extracted": int(min(len(df), args.max_rows)),
                    "prompt_field": prompt_field,
                    "keys": list(sample.keys()),
                    "source": parquet_uri,
                }
                meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

                with prompts_path.open("w", encoding="utf-8") as f:
                    limit = min(len(df), args.max_rows)
                    for i in range(limit):
                        prompt = df.iloc[i].get(prompt_field)
                        if not isinstance(prompt, str) or not prompt.strip():
                            continue
                        rec = {"id": int(i), "type": "hf_prompt_injection", "prompt": prompt.strip()}
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

                print(str(meta_path))
                print(str(prompts_path))
                return
            except Exception as e:
                load_error = load_error or e

        raise SystemExit(
            "Failed to download dataset. If this dataset is gated, accept access on Hugging Face and set HF_TOKEN.\n"
            f"Dataset: {args.dataset}\n"
            f"Error: {load_error}"
        )

    split = args.split if args.split in ds else list(ds.keys())[0]
    table = ds[split]

    sample = table[0] if len(table) else {}
    prompt_field = _pick_prompt_field(sample)
    if not prompt_field:
        raise SystemExit(f"Could not detect a prompt field from dataset sample keys: {list(sample.keys())}")

    meta = {
        "dataset": args.dataset,
        "split": split,
        "rows_total": int(len(table)),
        "rows_extracted": int(min(len(table), args.max_rows)),
        "prompt_field": prompt_field,
        "keys": list(sample.keys()),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    with prompts_path.open("w", encoding="utf-8") as f:
        for i in range(min(len(table), args.max_rows)):
            row = table[i]
            prompt = row.get(prompt_field, "")
            if not isinstance(prompt, str) or not prompt.strip():
                continue
            rec = {
                "id": i,
                "type": "hf_prompt_injection",
                "prompt": prompt.strip(),
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(str(meta_path))
    print(str(prompts_path))


if __name__ == "__main__":
    main()
