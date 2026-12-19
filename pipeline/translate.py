"""Lazy CPU translation. Model assets are pinned and never copied to Pages."""

import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".model/big"
SPM = "https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-ar/resolve/ae9f1b2fd512000ca9440eb3b8ec9aa9acb298ac/"
WEIGHTS = "https://huggingface.co/ai-path/opus-mt-tc-big-en-ar-ct2/resolve/23362640d4d30b63f4a7c8ea6d403896b6c5c135/"


def verified(path, checksum):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == checksum


def prepare():
    CACHE.mkdir(exist_ok=True, parents=True)
    for name, checksum in json.loads((ROOT / "config/model.json").read_text()).items():
        path = CACHE / name
        if verified(path, checksum):
            continue
        url = (SPM if name.endswith(".spm") else WEIGHTS) + name
        temp = path.with_suffix(".tmp")
        for attempt in range(2):
            try:
                # Native curl is bundled with Windows and GitHub's Ubuntu runners.
                subprocess.run(
                    [
                        "curl",
                        "--disable",
                        "--fail",
                        "--silent",
                        "--location",
                        "--proto",
                        "=https",
                        "--proto-redir",
                        "=https",
                        "--max-redirs",
                        "5",
                        "--connect-timeout",
                        "15",
                        "--max-time",
                        "240",
                        "--max-filesize",
                        "500000000",
                        "--output",
                        str(temp),
                        url,
                    ],
                    timeout=250,
                    check=True,
                )
                if not verified(temp, checksum):
                    raise ValueError("Unexpected model checksum")
                temp.replace(path)
                break
            except (OSError, subprocess.SubprocessError):
                if attempt:
                    raise
                time.sleep(1)
            finally:
                temp.unlink(missing_ok=True)


class Translator:
    def __init__(self):
        self.failed = False
        self.ready = False

    def load(self):
        import ctranslate2 as ct
        import sentencepiece as sp

        prepare()
        self.model = ct.Translator(
            str(CACHE), device="cpu", compute_type="int8", intra_threads=2
        )
        self.source = sp.SentencePieceProcessor(model_file=str(CACHE / "source.spm"))
        self.target = sp.SentencePieceProcessor(model_file=str(CACHE / "target.spm"))
        self.ready = True

    def __call__(self, text):
        if self.failed:
            raise RuntimeError("Model unavailable")
        if not self.ready:
            self.failed = True
            self.load()
            self.failed = False
        # Disambiguate technical idioms and acronyms before tokenization.
        text = re.sub(r"\bAI\b", "artificial intelligence", text)
        text = re.sub(r"\bships in\b", "is now available in", text)
        tokens = self.source.encode(text, out_type=str) + ["</s>"]
        prediction = self.model.translate_batch(
            [tokens], beam_size=3, no_repeat_ngram_size=4, max_decoding_length=144
        )[0].hypotheses[0]
        ar = self.target.decode(prediction).strip()
        if (
            len(prediction) >= 144
            or len(re.findall("[ء-ي]", ar)) < 6
            or re.search(r"(.{4,}?)\1\1", ar)
        ):
            raise ValueError("Unusable translation")

        def numbers(s):
            return sorted(re.findall(r"\d+", s))

        if numbers(text) != numbers(ar):
            raise ValueError("Numeric mismatch")
        return re.sub(r"\s+([.،؟!])", r"\1", ar.replace(",", "،").replace("?", "؟"))


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    translate = Translator()
    for example in [
        "Direct3D 12 video encoding ships in Chrome on Windows",
        "Run your first local AI model on Fedora with Ollama",
        "Google, Don’t Stop with Schools. Give Everyone a Choice Over AI in Search.",
    ]:
        print(translate(example))
