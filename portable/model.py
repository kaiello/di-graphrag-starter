"""Encoder contract is part of the seal and checked again on every read."""
from di_text import canonical, digest
from retrieval.assets import E5, FILES

PROFILE = {"model": E5, "sha256": {n: FILES[n][1] for n in ("model.onnx", "tokenizer.json")},
           "dimensions": 384, "pool": "attention-mask-mean", "normalization": "l2",
           "max_tokens": 512, "passage": "passage: ", "query": "query: "}
PROFILE_ID = digest(canonical(PROFILE))


def embed(projection):
    from retrieval.encoder import encode
    return {"profile": PROFILE, "profile_id": PROFILE_ID,
            "vectors": [[row["evidence_id"], PROFILE_ID, encode(row["quote"])]
                        for row in projection["rows"]]}
