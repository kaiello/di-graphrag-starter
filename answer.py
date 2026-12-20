"""Optional local model. Only exact, independently re-opened citations can pass."""
from functools import cache
from importlib.metadata import version
import json
from pathlib import Path
import re
from uuid import uuid4

from retrieval.assets import QWEN, FILES, asset
from retrieval.manual import DEFINITION

RUNTIME = "0.3.16"
CONFIG = dict(n_ctx=2048, n_threads=4, n_gpu_layers=0, seed=42)
SAMPLING = dict(temperature=0, max_tokens=96, stop=["<|im_end|>", "<|endoftext|>"])


def parse(text, result):
    match = re.fullmatch(r"\[E([1-9][0-9]?)\] (.+)", text.strip())
    if match and int(match[1]) <= len(result["evidence"]):
        row = result["evidence"][int(match[1]) - 1]
        if row["quote"] == match[2]:
            return {key: value for key, value in row.items() if key not in ("score", "lanes")}
    return None


def validate(text, result, reopened, *, predicate=None):
    """Validate citation integrity and, when supplied, the caller's answer rule."""
    if not result["evidence"] and text.strip() == "ABSTAIN":
        return {"status": "abstained"}
    cited = parse(text, result)
    if (cited and cited == reopened and cited["release"] == result["release"]
            and (predicate is None or predicate(cited))):
        return {"status": "verified", "citation": cited}
    return {"status": "rejected"}


def runtime():
    if version("llama-cpp-python") != RUNTIME:
        raise RuntimeError(f"Use llama-cpp-python=={RUNTIME}")
    from llama_cpp import Llama

    return Llama(model_path=asset("qwen.gguf", download=True), verbose=False, **CONFIG)


def is_definition(row):
    return row["quote"] == DEFINITION


def retrieve(query, expected):
    result = query("search", "fusion", "sensor offset", "--k", "2", "--expect", expected)
    if not isinstance(result["evidence"], list):
        raise ValueError("Invalid evidence response")
    if result["evidence"] and (result["release"] != expected or
                               any(row["release"] != expected for row in result["evidence"])):
        raise ValueError("Unexpected evidence edition")
    return result


def ask(query, model_factory, expected):
    """Application policy for the single synthetic question."""
    result = retrieve(query, expected)
    rows = result["evidence"]
    if not any(is_definition(row) for row in rows):
        reason = "insufficient_support" if rows else "no_verified_evidence"
        return {"expected_release": expected, "retrieval": result, "model_called": False,
                "prompt": None, "raw": None, "usage": None,
                "validation": {"status": "abstained", "reason": reason}}
    return generate(query, model_factory(), expected, result)


def generate(query, model, expected, result):
    lines = [f"[E{i}] {r['quote']}" for i, r in enumerate(result["evidence"], 1)]
    context = "\n".join(lines) or "(no evidence)"
    prompt = (
        "<|im_start|>system\nYou are an extractive question answering assistant. "
        "Copy the one evidence line that directly answers the question, including its "
        "[E#] label and all punctuation. Output only that line. "
        "If there is no evidence, output only ABSTAIN.<|im_end|>\n"
        f"<|im_start|>user\nEvidence:\n{context}\n\nQuestion: What is sensor offset?"
        "<|im_end|>\n<|im_start|>assistant\n"
    )
    completion = model.create_completion(prompt, **SAMPLING)
    raw = completion["choices"][0]["text"]
    cited = parse(raw, result)
    reopened = query("source", expected, cited["evidence_id"]) if cited else None
    return {"expected_release": expected, "retrieval": result, "prompt": prompt,
            "model_called": True, "raw": raw, "usage": completion["usage"],
            "validation": validate(raw, result, reopened, predicate=is_definition)}


def gate(query, *, application=False):
    """Keep two-generation compliance separate from the application's no-call policy."""
    model = cache(runtime)
    mode = "app-gate" if application else "llm-compliance"
    report = {"gate": mode, "model": QWEN, "sha256": FILES["qwen.gguf"][1],
              "llama_cpp_python": RUNTIME, "runtime": CONFIG, "sampling": SAMPLING, "cases": []}
    path = Path("out") / f"{mode}-{uuid4().hex}.json"
    path.parent.mkdir(exist_ok=True)
    for rel in ("r2", "r1"):
        if application:
            case = ask(query, model, rel)
        else:
            result = retrieve(query, rel)
            case = generate(query, model(), rel, result)
        report["cases"].append(case)
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"expected": rel, "retrieved": len(case["retrieval"]["evidence"]),
                          "model_called": case["model_called"], "raw": case["raw"],
                          "validation": case["validation"]}))
    positive, negative = report["cases"]
    hit = positive["validation"].get("citation", {})
    if (not positive["model_called"] or positive["retrieval"]["release"] != "r2"
            or hit.get("physical_page") != 3 or hit.get("printed_label") != "A-2"
            or negative["retrieval"]["evidence"] or negative["model_called"] != (not application)
            or negative["validation"]["status"] != "abstained"
            or (application and negative["validation"].get("reason") != "no_verified_evidence")):
        raise SystemExit(f"{mode} failed. See {path}")
    print(f"{mode} passed.", path)
