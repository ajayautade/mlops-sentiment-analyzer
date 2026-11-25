"""
Download the pinned model revision into the HuggingFace cache, then prove it
loads fully offline. Run during `docker build` so containers start without
network access (the runtime image sets HF_HUB_OFFLINE=1).

Model name and revision come from app/config.py (overridable with the
MODEL_NAME / MODEL_REVISION environment variables).
"""

import os
import subprocess
import sys

from huggingface_hub import snapshot_download

from app.config import load_settings

# Only what the PyTorch pipeline needs — skips the ONNX/TF/Rust/.bin duplicates.
ALLOW_PATTERNS = [
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
]


def main() -> None:
    s = load_settings()
    path = snapshot_download(
        repo_id=s.model_name,
        revision=s.model_revision,
        allow_patterns=ALLOW_PATTERNS,
    )
    print(f"Downloaded {s.model_name}@{s.model_revision} to {path}")

    # Verify the cached copy is sufficient on its own. huggingface_hub reads
    # HF_HUB_OFFLINE at import time, so this must run in a fresh interpreter.
    subprocess.run(
        [sys.executable, os.path.abspath(__file__), "--verify-offline"],
        env={**os.environ, "HF_HUB_OFFLINE": "1"},
        check=True,
    )


def verify_offline() -> None:
    from transformers import pipeline

    s = load_settings()
    pipe = pipeline(
        "sentiment-analysis",
        model=s.model_name,
        revision=s.model_revision,
        truncation=True,
        max_length=s.max_input_length,
    )
    print("Offline load OK:", pipe("Model downloaded successfully")[0])


if __name__ == "__main__":
    if "--verify-offline" in sys.argv:
        verify_offline()
    else:
        main()
