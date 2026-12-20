"""E5-small-v2, English asymmetric retrieval on CPU."""
from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .assets import asset


@cache
def runtime():
    folder = Path("/models")
    tokenizer = Tokenizer.from_file(asset("tokenizer.json", folder))
    tokenizer.enable_truncation(max_length=512)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    model = ort.InferenceSession(asset("model.onnx", folder), options,
                                 providers=["CPUExecutionProvider"])
    return tokenizer, model


def encode(text, *, query=False):
    tokenizer, model = runtime()
    tokens = tokenizer.encode(("query: " if query else "passage: ") + text)
    mask = np.array([tokens.attention_mask], dtype=np.int64)
    inputs = {"input_ids": np.array([tokens.ids], dtype=np.int64),
              "attention_mask": mask,
              "token_type_ids": np.array([tokens.type_ids], dtype=np.int64)}
    hidden, = model.run(["last_hidden_state"], inputs)
    pooled = (hidden[0] * mask[0, :, None]).sum(axis=0) / mask.sum()
    vector = pooled / np.linalg.norm(pooled)
    if vector.shape != (384,) or not np.isfinite(vector).all():
        raise ValueError("Invalid E5 embedding")
    return str(vector.tolist())
