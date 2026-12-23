"""Compare texts by meaning with a small model that runs inside the app.

The model is all-MiniLM-L6-v2, stored with 8-bit weights (23 MB). It turns a text into a
list of numbers, and texts that mean similar things get similar lists. It writes nothing,
and no question leaves the server for it.

Rebuild the saved passage vectors after the pages change: python -m policy_qa.meaning
"""

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

Vectors = NDArray[np.float32]

FOLDER = Path(__file__).parent / "minilm"
MODEL, VOCABULARY, SAVED = FOLDER / "model.onnx", FOLDER / "vocab.txt", FOLDER / "passages.npz"
MAX_PIECES = 254  # the model reads 256, and two mark the start and the end
_WORD = re.compile(r"[^\W_]+|[^\w\s]|_")


class Meaning:
    def __init__(self) -> None:
        words = VOCABULARY.read_text(encoding="utf-8").splitlines()
        self._ids = {word: number for number, word in enumerate(words)}
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1  # the site has half a processor
        options.enable_cpu_mem_arena = False  # keeps memory low between questions
        self._model = ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])

    def pieces(self, text: str) -> list[int]:
        """Cut a text into the model's word pieces (WordPiece, lower case, no accents)."""
        plain = unicodedata.normalize("NFD", text.lower())
        plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
        found: list[int] = []
        for word in _WORD.findall(plain):
            start, inside = 0, []
            while start < len(word):
                prefix = "##" if start else ""
                for end in range(len(word), start, -1):
                    if (piece := self._ids.get(prefix + word[start:end])) is not None:
                        break
                else:
                    inside = [self._ids["[UNK]"]]
                    break
                inside.append(piece)
                start = end
            found += inside
        return found

    def vector(self, text: str) -> Vectors:
        pieces = [self._ids["[CLS]"], *self.pieces(text)[:MAX_PIECES], self._ids["[SEP]"]]
        ids = np.array([pieces], dtype=np.int64)
        inputs = {
            "input_ids": ids,
            "attention_mask": np.ones_like(ids),
            "token_type_ids": np.zeros_like(ids),
        }
        mean = np.asarray(self._model.run(None, inputs)[0], dtype=np.float32)[0].mean(axis=0)
        unit: Vectors = mean / np.linalg.norm(mean)
        return unit

    def vectors(self, texts: Sequence[str]) -> Vectors:
        """One row per text. The site's pages are read from a file, not worked out again."""
        if SAVED.exists():
            with np.load(SAVED) as saved:
                if str(saved["key"]) == _key(texts):
                    rows: Vectors = saved["vectors"].astype(np.float32)
                    return rows
        return np.stack([self.vector(text) for text in texts])


def _key(texts: Sequence[str]) -> str:
    """Changes when a passage or the model does."""
    digest = hashlib.sha256(model_fingerprint().encode())
    digest.update("\0".join(texts).encode())
    return digest.hexdigest()


@cache
def model_fingerprint() -> str:
    return hashlib.sha256(MODEL.read_bytes()).hexdigest()[:16]


@cache
def shared() -> Meaning:
    """One copy of the model for the whole process."""
    return Meaning()


def main() -> None:
    from policy_qa.chunking import chunk_corpus
    from policy_qa.documents import load_corpus

    texts = [chunk.search_text for chunk in chunk_corpus(load_corpus(Path("corpus/emory")))]
    rows = np.stack([shared().vector(text) for text in texts]).astype(np.float16)
    np.savez_compressed(SAVED, key=_key(texts), vectors=rows)
    print(f"Saved {len(texts)} passages, {SAVED.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
