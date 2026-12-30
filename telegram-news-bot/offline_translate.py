"""Last-resort English → Russian translation, without a remote translation API.

The Argos en→ru 1.9 package supplies CTranslate2 weights and SentencePiece.
Only those files are extracted; the official versioned archive is SHA-256 pinned.
"""
import hashlib
import os
import re
import shutil
import tempfile
import textwrap
import time
import zipfile
from functools import lru_cache
from pathlib import Path

MODEL_URL = "https://argos-net.com/v1/translate-en_ru-1_9.argosmodel"
MODEL_SHA256 = "591d743ae103752b88ffc38785c50421320f4eff93c8967e0d3d2e14d4e27811"
MODEL_NAME = "translate-en_ru-1_9"
FILES = (
    "sentencepiece.model",
    "model/config.json",
    "model/model.bin",
    "model/shared_vocabulary.json",
)


def model_path():
    root = Path(os.getenv("OFFLINE_MODEL_DIR", Path(__file__).with_name(".cache") / "translation"))
    return root / MODEL_NAME


def prepare_model():
    import requests

    dest = model_path()
    if all((dest / name).is_file() for name in FILES):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        temp = Path(temp)
        archive = temp / "model.zip"
        digest = hashlib.sha256()
        with requests.get(MODEL_URL, stream=True, timeout=(10, 30)) as response:
            response.raise_for_status()
            with archive.open("wb") as file:
                size = 0
                deadline = time.monotonic() + 120
                for chunk in response.iter_content(1024 * 1024):
                    if time.monotonic() > deadline:
                        raise TimeoutError("Offline translation model download took too long")
                    size += len(chunk)
                    if size > 230 * 1024 * 1024:
                        raise ValueError("Offline translation model archive is unexpectedly large")
                    digest.update(chunk)
                    file.write(chunk)
        if digest.hexdigest() != MODEL_SHA256:
            raise ValueError("Offline translation model checksum mismatch")
        staged = temp / MODEL_NAME
        with zipfile.ZipFile(archive) as package:
            for name in FILES:
                target = staged / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(f"{MODEL_NAME}/{name}") as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        # Keep a partial cache recoverable, without overwriting unrelated files.
        dest.mkdir(exist_ok=True)
        for name in FILES:
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged / name, target)
    return dest


@lru_cache(maxsize=1)
def _load():
    import ctranslate2
    import sentencepiece

    path = prepare_model()
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(path / "sentencepiece.model"))
    translator = ctranslate2.Translator(str(path / "model"), device="cpu",
                                        compute_type="int8", intra_threads=2)
    return tokenizer, translator


def _segments(text):
    # Avoid truncating long clauses at the model's decoding/input limit.
    for sentence in re.split(r"(?<=[.!?…])\s+", text.strip()):
        yield from textwrap.wrap(sentence, width=500, break_long_words=False,
                                 break_on_hyphens=False)


def translate(parts):
    """Preserve paragraph count and order; blank lines stay blank."""
    tokenizer, translator = _load()
    segments, owners = [], []
    results = [[] for _ in parts]
    for i, part in enumerate(parts):
        for segment in _segments(part):
            segments.append(segment)
            owners.append(i)
    for start in range(0, len(segments), 16):
        batch = segments[start:start + 16]
        tokens = tokenizer.encode(batch, out_type=str)
        values = translator.translate_batch(tokens, beam_size=2, max_input_length=1024,
                                            max_decoding_length=512, max_batch_size=16)
        for owner, value in zip(owners[start:start + 16], values):
            results[owner].append(tokenizer.decode(value.hypotheses[0]))
    return [" ".join(result) for result in results]
