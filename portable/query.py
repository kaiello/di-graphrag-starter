"""Read-only local worker. Peer identity is fixed outside the question interface."""
import argparse
from contextlib import contextmanager
import json

from di_text import canonical
from retrieval import nlq
from retrieval.rank import ranked
from . import pack
from .model import PROFILE, PROFILE_ID


class Repository:
    ranked = staticmethod(ranked)

    @contextmanager
    def request(self, c, expect):
        with c.transaction():
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            head = c.execute("""
                SELECT scope,rel,generation,model,provenance FROM eligible LIMIT 1
            """).fetchone()
            if not head or expect not in (None, head[1]):
                yield None
                return
            self.cfg = pack.config()
            pack.require(head[0] == self.cfg["scope"] and head[3] == PROFILE_ID
                         and head[4]["inputs"] == self.cfg["inputs"]
                         and canonical(head[4]["profile"]) == canonical(PROFILE), "pack mismatch")
            yield head[:3]

    def reopen(self, c, pin, eid):
        row = c.execute("""
            SELECT data FROM eligible WHERE (scope,rel,generation,eid)=(%s,%s,%s,%s)
        """, (*pin, eid)).fetchone()
        return pack.verify(self.cfg, pin, row[0]) if row else None

    def graph(self, c, pin, alias):
        hits = c.execute("""
            WITH visible AS MATERIALIZED (
                SELECT * FROM claim WHERE (scope,rel,generation)=(%s,%s,%s)
            )
            SELECT r.data,d.data,r.src,r.dst,d.src FROM visible r
            JOIN visible d ON r.dst=d.dst AND d.kind='DEFINES'
            WHERE r.kind='SEE_ALSO' AND split_part(r.data->>'quote', ':', 1)=%s
            LIMIT 2
        """, (*pin, alias)).fetchall()
        if len(hits) != 1:
            return []
        ref, definition, src, dst, passage = hits[0]
        pack.require(ref["revision_id"] == definition["revision_id"] and
                     pack.links(ref, "glossary") == ("SEE_ALSO", (src, dst)) and
                     pack.links(definition, "glossary") == ("DEFINES", (passage, dst)),
                     "unverified graph relation")
        return [ref, definition]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["ask", "search", "source"])
    cli.add_argument("text")
    cli.add_argument("--expect")
    cli.add_argument("--generation", type=pack.generation)
    cli.add_argument("--no-graph", action="store_true")
    args = cli.parse_args()
    if args.action == "source" and (not args.expect or args.generation is None):
        cli.error("source requires --expect and --generation")
    if args.generation == 0:
        cli.error("--generation must identify a published generation")
    import psycopg
    repo = Repository()
    try:
        with psycopg.connect(autocommit=True) as c:
            if args.action == "source":
                with repo.request(c, args.expect) as pin:
                    result = (repo.reopen(c, pin, args.text)
                              if pin and pin[2] == args.generation else None)
            else:
                result = nlq.ask(c, args.text, expect=args.expect, generation=args.generation,
                                 graph=not args.no_graph, passages=args.action == "search",
                                 backend=repo)
        print(json.dumps(result))
    except Exception as exc:
        print(json.dumps({"status": "error", "type": type(exc).__name__}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
