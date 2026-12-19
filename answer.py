"""Optional local model. Only exact, independently re-opened citations can pass."""
from importlib.metadata import version
import json
from pathlib import Path
import re

from retrieval.assets import QWEN, FILES, asset

RUNTIME = "0.3.16"
CONFIG = dict(n_ctx=2048, n_threads=4, n_gpu_layers=0, seed=42)
SAMPLING = dict(temperature=0, max_tokens=96, stop=["<|im_end|>", "<|endoftext|>"])


def parse(text, result):
    match = re.fullmatch(r"\[E([1-9])\] (.+)", text.strip())
    if match and int(match[1]) <= len(result["evidence"]):
        row = result["evidence"][int(match[1]) - 1]
        if row["quote"] == match[2]:
            return {key: value for key, value in row.items() if key not in ("score", "lanes")}
    return None


def validate(text, result, reopened):
    if not result["evidence"] and text.strip() == "ABSTAIN":
        return {"status": "abstained"}
    cited = parse(text, result)
    if (cited and cited == reopened and cited["release"] == result["release"]
            and cited["quote"].startswith("sensor offset: ")):
        return {"status": "verified", "citation": cited}
    return {"status": "rejected"}


def runtime():
    if version("llama-cpp-python") != RUNTIME:
        raise RuntimeError(f"Use llama-cpp-python=={RUNTIME}")
    from llama_cpp import Llama

    return Llama(model_path=asset("qwen.gguf", download=True), verbose=False, **CONFIG)


def ask(query, model, expected):
    """A bounded extractive QA test on the synthetic glossary."""
    result = query("search", "fusion", "sensor offset", "--k", "2", "--expect", expected)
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
            "raw": raw, "usage": completion["usage"],
            "validation": validate(raw, result, reopened)}


def gate(query):
    model = runtime()
    report = {"model": QWEN, "sha256": FILES["qwen.gguf"][1], "llama_cpp_python": RUNTIME,
              "runtime": CONFIG, "sampling": SAMPLING, "cases": []}
    path = Path("out/llm-gate.json")
    path.parent.mkdir(exist_ok=True)
    for rel in ("r2", "r1"):
        case = ask(query, model, rel)
        report["cases"].append(case)
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"expected": rel, "retrieved": len(case["retrieval"]["evidence"]),
                          "raw": case["raw"], "validation": case["validation"]}))
    positive, negative = report["cases"]
    hit = positive["validation"].get("citation", {})
    if (positive["retrieval"]["release"] != "r2" or hit.get("physical_page") != 3
            or hit.get("printed_label") != "A-2" or negative["retrieval"]["evidence"]
            or negative["validation"]["status"] != "abstained"):
        raise SystemExit(f"Gate failed. See {path}")
    print("Gate passed.", path)
