"""One bounded end-to-end check of versioned synthetic originals, on loopback only."""
import argparse
from contextlib import contextmanager, suppress
from dataclasses import replace
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

import conform
from di_text import Rejected, canonical, digest
from moto_evidence import Evidence, bindings, check, materialize, upload
from moto_local import LocalError, Store, standalone
from portable import pack
import starter

# Only known contract diagnostics may cross the CLI error boundary.
PUBLIC_REJECTIONS = {
    "invalid project", "project already exists", "linked staging path", "invalid DI_STARTER_TAG",
    "unexpected local image", "expected linux/amd64 images", "expected two images",
    "original digest", "pack changed during init", "model changed during init",
    "service unavailable", "wrong platform", "locator mismatch", "unexpected support count",
}
BRIAR = starter.BASE / "examples/briar"
EXPECTED = {
    "manifest": "170fee8f92e022cf4864879eeae4b950d4fc9959057d74b804b0ed4b43afecbb",
    "mapping": "2d1553c2ba88183b757926f3a1f201adea8a37c4a4f9536e50bafb3ea4571b33",
    "grants": "f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e",
}
TRUTH = "499c9855942f2a88862ed1dca4c876198dac818d8e079a6cbfbe21224379da6d"


def exercise(name, store, cfg, pins, truth):
    def access(reader):
        return Evidence(store, cfg, pins,
                        lambda *args: starter.worker(name, list(args), reader=reader))

    reader = access("reader")
    first, second = pins["briar-r1.pdf"], pins["briar-r2.pdf"]
    report = {"answers": [], "seals": {}}

    def state(rel, number):
        status = starter.main([name, "status"])
        check((status["release"], status["generation"]) == (rel, number), "wrong_active_release")
        return status

    def edition(rel, number, pin):
        state(rel, number)
        check(store.latest_id(first.key) == second.version_id, "unexpected_latest")
        answer = reader.ask(truth["alias"], rel, number)
        check(answer["status"] == "answered" and answer["path"] == ["SEE_ALSO", "DEFINES"],
              "missing_graph_support")
        conform.match(answer["evidence"], truth[rel][:2])
        check(all(r["object"]["version_id"] == pin.version_id for r in answer["evidence"]),
              "wrong_cited_version")
        report["answers"].append(answer)
        return answer["evidence"]

    def withheld(actor, rel, number, eid):
        before = store.reads
        check(not actor.reopen(rel, number, [eid]) and before == store.reads, "unsafe_reopen")

    state(None, 0)
    report["seals"]["r1"] = starter.main([name, "replay", "r1", "0"])["seal"]
    original = edition("r1", 1, first)
    one = original[-1]["evidence_id"]
    withheld(access("limited"), "r1", 1, one)
    withheld(access("outsider"), "r1", 1, one)
    withheld(reader, "r1", 1, "evidence:" + "0" * 64)
    for question, graph in ((truth["alias"], False), (truth["miss"], True)):
        check(reader.ask(question, "r1", 1, graph=graph)["status"] == "abstained",
              "unexpected_answer")

    # Exercise the same authorized read path with a valid local snapshot.
    # Never alter the real map, staged files or published database.
    report["failures"] = []
    for wrong, expected in (("", "invalid_version"), (str(uuid4()), "object_http_404"),
                            (second.version_id, "object_digest_mismatch")):
        bad = {**pins, "briar-r1.pdf": replace(first, version_id=wrong)}
        try:
            Evidence(store, cfg, bad, reader.query).reopen("r1", 1, [one])
        except LocalError as exc:
            check(str(exc) == expected, "unexpected_integrity_failure")
            report["failures"].append(expected)
        else:
            raise LocalError("unsafe_object_fallback")

    report["seals"]["r2"] = starter.main([name, "replay", "r2", "1"])["seal"]
    current = edition("r2", 2, second)
    withheld(reader, "r1", 1, one)
    withheld(reader, "r2", 2, one)
    md = reader.ask(truth["other"], "r2", 2)
    conform.match(md["evidence"], truth["r2"][2:])
    withheld(access("limited"), "r2", 2, md["answer_evidence_id"])
    report["procedure"] = md

    restored = starter.main([name, "promote", "r1", "--generation", "2"])
    check(restored["seal"] == report["seals"]["r1"], "rollback_seal")
    back = edition("r1", 3, first)
    check(canonical(back) == canonical(original), "rollback_support")
    withheld(reader, "r1", 1, one)
    withheld(reader, "r2", 2, current[-1]["evidence_id"])
    report["final"] = state("r1", 3)
    report["passed"] = ["latest-is-r2", "graph-off", "unsupported", "missing", "limited",
                        "outsider", "wrong-release", "stale-generation", "rollback"]
    return report


@contextmanager
def running_project(name, store, cfg, pins):
    build = None
    try:
        with TemporaryDirectory(dir=starter.output()) as directory:
            root = Path(directory)
            materialize(store, cfg, pins, BRIAR, root)
            build = starter.initialize(name, root)
        yield build
    except BaseException:
        # Init owns partial failures. Never stop a project we did not start,
        # or let a secondary stop failure replace a verification failure.
        if build is not None:
            with suppress(Exception):
                starter.lifecycle(name, "stop")
        raise
    else:
        starter.lifecycle(name, "stop")


def run(name, endpoint):
    project = starter.project(name)
    run_id = uuid4().hex
    store = Store(endpoint, "di-briar-" + run_id)
    # Repeat the same check in initialize after staging in case ownership changed.
    starter.require_available(project)
    check(version("moto") == "5.2.7", "unexpected_moto_version")
    cfg = pack.config(BRIAR)
    key = pack.read(starter.BASE / "conformance/briar.json")
    check(cfg["inputs"] == EXPECTED and digest(key) == TRUTH, "untrusted_pack")
    with standalone(endpoint):
        pins = upload(store, cfg, BRIAR, order=("r1", "r2"))
        first, second = pins["briar-r1.pdf"], pins["briar-r2.pdf"]
        check(first.key == second.key and first.version_id != second.version_id
              and store.latest_id(first.key) == second.version_id, "unversioned_control")
        with running_project(name, store, cfg, pins) as build:
            images, _ = conform.isolation(name, starter.service_ids(name), build["images"])
            report = exercise(name, store, cfg, pins, pack.decode(key))
    result = {"status": "passed", "project": name, "run_id": run_id, "moto": version("moto"),
              "inputs": cfg["inputs"], "truth": TRUTH, "images": images, "objects": bindings(cfg, pins),
              "latest_pdf_version": second.version_id, **report}
    (project / "moto-receipt.json").write_bytes(canonical(result))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project")
    cli.add_argument("--endpoint", required=True)
    args = cli.parse_args()
    try:
        result = run(args.project, args.endpoint)
    except Exception as exc:
        reason = type(exc).__name__
        if isinstance(exc, LocalError) or (isinstance(exc, Rejected) and str(exc) in PUBLIC_REJECTIONS):
            reason = str(exc)
        print(json.dumps({"status": "failed", "reason": reason}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
