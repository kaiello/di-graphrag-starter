"""Operator-only conformance driver. Expected answers never enter the build or mounts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

from di_text import canonical, digest
from portable import pack
from portable.model import PROFILE_ID
from portable.pack import require
import starter


def isolation(name, services, expected):
    rows = json.loads(starter.pod("inspect", *services.values()))
    root = starter.project(name).name
    ids, mounts = {}, {}
    roles = {v: k for k, v in services.items()}
    for row in rows:
        service = roles[row["Id"]]
        target = {"loader": "pipeline", "pipeline": "pipeline", "db": "db"}.get(service, "query")
        image = row["Image"].removeprefix("sha256:")
        require(ids.setdefault(target, image) == image and
                image == expected.get(target, image), "unexpected application image")
        require(row["HostConfig"]["NetworkMode"] == "none", "network enabled")
        paths = {"/run/di": root + "_pg_socket"}
        if service == "db":
            paths.update({"/var/lib/postgresql/data": root + "_pg_data",
                          "/etc/di_hba.conf": f"/out/{root}/hba.conf",
                          "/etc/di_ident.conf": f"/out/{root}/ident.conf"})
        else:
            paths.update({"/pack": f"/out/{root}/pack", **{
                "/models/" + n: f"/out/{root}/" + n for n in starter.MODELS}})
            if service in ("pipeline", "loader"):
                paths["/work"] = f"/out/{root}/work"
            if service == "pipeline":
                del paths["/run/di"]
                require(not any(v.startswith("PG") for v in row["Config"]["Env"]), "DB access")
        actual = {m["Destination"]: m for m in row["Mounts"]}
        require(actual.keys() == paths.keys(), "unexpected mount")
        for dest, source in paths.items():
            m = actual[dest]
            if source.startswith("/"):
                require(m["Source"].endswith(source), "wrong bind")
            else:
                require(m["Name"] == source, "wrong volume")
            require(m["RW"] == ((service == "db" and not dest.startswith("/etc/")) or
                                 (service == "pipeline" and dest == "/work")), "mount mode")
        mounts[service] = sorted(paths)
    records = json.loads(starter.pod("image", "inspect", *ids.values()))
    metadata = {i["Id"].removeprefix("sha256:"): i for i in records}
    require(all((m["Os"], m["Architecture"]) == ("linux", "amd64")
                for m in metadata.values()), "wrong platform")
    return {k: {"id": v, "digest": metadata[v]["Digest"], "arch": metadata[v]["Architecture"],
                "os": metadata[v]["Os"]}
            for k, v in ids.items()}, mounts


PROBE = """
import psycopg
import json
try:
    psycopg.connect(user='postgres')
except psycopg.OperationalError as exc:
    if 'Peer authentication failed' not in str(exc):
        raise
else:
    raise RuntimeError('peer escalation')
with psycopg.connect(autocommit=True) as c:
    for sql in ['SET ROLE postgres', 'SELECT * FROM item', 'UPDATE active SET generation=0 WHERE false']:
        try:
            c.execute(sql)
        except psycopg.errors.InsufficientPrivilege:
            continue
        raise RuntimeError('unexpected privilege')
    print(json.dumps(c.execute('SELECT current_user,count(*) FROM eligible').fetchone()))
"""


@contextmanager
def fault(path, changed):
    original = path.read_bytes()
    try:
        path.write_bytes(changed)
        yield
    finally:
        path.write_bytes(original)


def match(rows, truth):
    require(len(rows) == len(truth), "unexpected support count")
    for row, expected in zip(rows, truth, strict=True):
        require(canonical({k: row[k] for k in expected}) == canonical(expected), "locator mismatch")


def run(name, folder, oracle):
    raw = Path(oracle).read_bytes()
    truth = pack.decode(raw)
    root = starter.project(name)
    result = {"run_id": str(uuid4()), "project": name, "started": datetime.now(timezone.utc).isoformat(),
              "truth_sha256": digest(raw), "releases": {}, "cases": {}, "seals": {},
              "context": {p: digest(pack.read(starter.BASE / p)) for p in starter.CONTEXT}}
    build = starter.initialize(name, folder)
    services = starter.service_ids(name)
    result["images"], result["mounts"] = isolation(name, services, build["images"])
    cfg = pack.config(root / "pack")
    require(not list((root / "work").iterdir()), "expected empty storage")

    def call(*args, role="reader", code=0):
        return starter.worker(name, list(args), reader=role, code=code, services=services)

    def active(rel, generation, sealed):
        require(call("status") == {"release": rel, "generation": generation, "sealed": sealed},
                "unexpected state")

    def write(action, rel, epoch, reason=None):
        ans = call(action, rel, "--generation", str(epoch), code=2 if reason else 0)
        if reason:
            require(ans == {"status": "quarantined", "reason": reason}, "unexpected rejection")
            return
        data = ans["readback"]
        require(result["releases"].setdefault(rel, data) == data and
                result["seals"].setdefault(rel, ans["seal"]) == ans["seal"], "unstable replay")
        return ans["state"]

    def stages(rel):
        return {stage: call(stage, rel)["digest"] for stage in ("ingest", "embed", "graph")}

    def confirm(rel, artifacts):
        stored = result["releases"][rel]
        projection = pack.project(cfg, rel, root / "pack")
        links = pack.graph(cfg, projection)
        require(stored["scope"] == cfg["scope"] and stored["rows"] == projection["rows"]
                and stored["edges"] == links["edges"] and stored["permits"] == links["permits"]
                and stored["pairs"] == [[r["evidence_id"], PROFILE_ID] for r in projection["rows"]]
                and stored["provenance"]["artifacts"] == artifacts
                and stored["provenance"]["inputs"] == cfg["inputs"]
                and digest(canonical(stored)) == result["seals"][rel], "unexpected readback")

    def source(eid, rel, epoch, role="reader", code=0):
        return call("source", eid, "--expect", rel, "--generation", str(epoch), role=role, code=code)

    empty = {"status": "abstained", "evidence": []}

    def answers(rel, epoch):
        print("Verifying", rel, epoch, flush=True)
        expected = truth[rel]
        opts = ("--expect", rel, "--generation", str(epoch))
        answer = call("ask", truth["alias"], *opts)
        require(answer["status"] == "answered" and answer["path"] == ["SEE_ALSO", "DEFINES"]
                and answer["scope"] == cfg["scope"] and answer["release"] == rel
                and answer["generation"] == epoch and answer["answer"] == expected[1]["quote"],
                "graph answer")
        match(answer["evidence"], expected[:2])
        redirect, definition = answer["evidence"]
        eid = definition["evidence_id"]
        require(answer["answer_evidence_id"] == eid, "answer citation")
        for row in answer["evidence"]:
            require(source(row["evidence_id"], rel, epoch) == row, "source mismatch")
        other = call("ask", truth["other"], *opts)
        require(other["status"] == "answered" and other["answer"] == expected[2]["quote"]
                and other["path"] == [], "non-glossary answer")
        match(other["evidence"], expected[2:])
        step = other["answer_evidence_id"]
        require(source(step, rel, epoch, "limited") ==
                (other["evidence"][0] if rel == "r1" else None), "release grant")
        require(source(eid, rel, epoch, "limited") is None and
                source(eid, rel, epoch, "outsider") is None, "unauthorized reopen")
        if epoch == 3:
            require(source(eid, rel, 1) is None and call("ask", truth["alias"], "--expect",
                    rel, "--generation", "1") == empty, "stale after rollback")
            return
        plain = call("ask", truth["alias"], "--no-graph", *opts)
        require(plain == empty, "ablation should lack relation")
        ranked = call("search", truth["alias"], *opts)
        match(ranked["paths"][0]["rows"], expected[:2])
        other_hits = call("search", truth["other"], *opts)
        other_ranked = [r["evidence_id"] for r in other_hits["passages"]]
        require(step in other_ranked, "missing ranked procedure")
        require(call("ask", truth["miss"], *opts) == empty and
                call("ask", truth["alias"], *opts, role="limited") == empty and
                call("ask", truth["alias"], *opts, role="outsider") == empty, "unsafe answer")
        require(source(redirect["evidence_id"], rel, epoch, "limited") == redirect, "redirect grant")
        result["cases"][rel] = {"ranked": [r["evidence_id"] for r in ranked["passages"]],
                                "other_ranked": other_ranked,
                                "alias_support": [redirect["evidence_id"], eid],
                                "other_support": [step], "no_graph": plain["status"],
                                "exact": 2, "complete_support": 2, "retrieved": 2,
                                "abstentions": 3, "false_answers": 0}

    active(None, 0, [])
    one = stages("r1")
    write("load", "r1", 0)
    active(None, 0, ["r1"])
    write("promote", "r1", 0)
    confirm("r1", one)
    answers("r1", 1)
    require(stages("r1") == one, "stage replay")
    write("load", "r1", 1)
    write("promote", "r1", 1)
    active("r1", 1, ["r1"])

    print("Checking corrupt source and missing vector", flush=True)
    current = result["cases"]["r1"]["alias_support"][1]
    with fault(root / "pack" / "sources" / truth["r1"][1]["file"], b"truncated"):
        require(call("ingest", "r2", code=2)["reason"] == "original digest", "bad input")
        write("load", "r2", 1, "original digest")
        require(source(current, "r1", 1, code=3)["status"] == "error", "bad source reopen")
    active("r1", 1, ["r1"])
    two = stages("r2")
    path = root / "work" / "r2" / "embed.json"
    bad = pack.decode(path.read_bytes())
    bad["payload"]["vectors"].pop()
    del bad["sha256"]
    bad["sha256"] = digest(canonical(bad))
    with fault(path, canonical(bad)):
        write("load", "r2", 1, "embed mismatch")
    active("r1", 1, ["r1"])
    write("load", "r2", 1)
    confirm("r2", two)
    active("r1", 1, ["r1", "r2"])
    require(call("ask", truth["alias"], "--expect", "r2") == empty, "premature answer")
    with ThreadPoolExecutor(max_workers=2) as pool:
        contenders = [pool.submit(call, "promote", "r2", "--generation", "1", code=(0, 2))
                      for _ in range(2)]
        outcomes = [f.result() for f in contenders]
    require({"status": "quarantined", "reason": "stale generation"} in outcomes and
            sum(r.get("seal") == result["seals"]["r2"] for r in outcomes) == 1,
            "expected one promotion and one stale writer")
    write("promote", "r1", 1, "stale generation")
    write("load", "r1", 1, "stale generation")
    active("r2", 2, ["r1", "r2"])
    require(source(current, "r1", 1) is None and source(current, "r2", 2) is None, "stale read")
    answers("r2", 2)
    roles = {}
    for role in sorted(pack.ROLES):
        probe = json.loads(starter.pod("exec", services[role], "python", "-B", "-c", PROBE))
        require(probe == [role, sum(r == role for r, _ in result["releases"]["r2"]["permits"])],
                "reader permissions")
        roles[role] = probe[1]
    result["r2_visible"] = roles
    write("promote", "r1", 2)
    active("r1", 3, ["r1", "r2"])
    answers("r1", 3)
    result["passed"] = ["fresh", "sealed-before-active", "replay", "corrupt-source", "missing-vector",
                        "concurrent-promotion", "stale-writer", "stale-source", "partial", "denied", "peer-auth", "rollback"]
    result["final"] = call("status")
    (root / "receipt.json").write_bytes(canonical(result))
    print("PASS", name, result["run_id"], result["final"])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: python -B conform.py PROJECT PACK TRUTH.json")
    run(*sys.argv[1:])
