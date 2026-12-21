"""Read-only local worker. Peer identity is fixed outside the question interface."""
import argparse
from contextlib import contextmanager
import json

from di_text import canonical
from retrieval import nlq
from retrieval.rank import ranked
from . import pack
from .model import PROFILE, PROFILE_ID


# Materialize only permit-filtered claims at this request's active pin.
# Walk redirects forward and the terminal definition from term to passage.
PATHS = """
    WITH RECURSIVE visible AS MATERIALIZED (
        SELECT kind, data->>'evidence_id' AS eid,
               split_part(data->>'quote', ':', 1) AS label,
               CASE kind WHEN 'DEFINES' THEN dst ELSE src END AS enter_node,
               CASE kind WHEN 'DEFINES' THEN src ELSE dst END AS leave_node,
               jsonb_build_array(kind,src,dst,data) AS hop
        FROM claim WHERE (scope,rel,generation)=(%s,%s,%s)
    ), walk(kind,tail,visited,hops) AS (
        SELECT kind,leave_node,ARRAY[enter_node,leave_node],jsonb_build_array(hop)
        FROM visible
        WHERE enter_node <> leave_node
          AND kind='SEE_ALSO'
          AND (label=ANY(%s::text[]) OR eid=ANY(%s::text[]))
        UNION ALL
        SELECT v.kind,v.leave_node,array_append(w.visited,v.leave_node),
               w.hops || jsonb_build_array(v.hop)
        FROM walk w JOIN visible v ON v.enter_node=w.tail
        WHERE w.kind='SEE_ALSO' AND jsonb_array_length(w.hops)<3
          AND NOT (v.leave_node=ANY(w.visited))
    )
    SELECT hops FROM walk WHERE kind='DEFINES'
"""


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

    def paths(self, c, pin, aliases, hits):
        """Only complete, unambiguous, source-derived paths may leave the graph."""
        version = self.cfg["version"]
        pack.require(len(aliases) <= nlq.MAX_SEEDS and len(hits) <= nlq.K, "seed limit")
        ranks = {hit["evidence_id"]: i for i, hit in enumerate(hits, 1)}
        seeds = list(ranks) if version == "1.5" else []
        if not aliases and not seeds:
            return []
        found = {}
        for hops, in c.execute(PATHS, (*pin, aliases, seeds)).fetchall():
            steps, rows = [], []
            tail = None
            for kind, src, dst, row in hops:
                rule = self.cfg["rules"][row["document"]]
                pack.require((row["scope"], row["release"]) == pin[:2]
                             and pack.links(row, rule, version) == (kind, (src, dst)),
                             "unverified graph relation")
                start, tail_next = (dst, src) if kind == "DEFINES" else (src, dst)
                pack.require(tail is None or start == tail, "disconnected graph relation")
                tail = tail_next
                steps.append(kind)
                rows.append(row)
            pack.require(2 <= len(steps) <= 3 and
                         steps == ["SEE_ALSO"] * (len(steps) - 1) + ["DEFINES"], "invalid path")
            if version == "1.4":
                pack.require(len(rows) == 2 and rows[0]["revision_id"] == rows[1]["revision_id"],
                             "invalid legacy path")
            eid = rows[0]["evidence_id"]
            literal = steps[0] == "SEE_ALSO" and rows[0]["quote"].partition(":")[0] in aliases
            pack.require(literal or eid in seeds, "unverified seed")
            pack.require(eid not in found, "ambiguous graph path")
            seed = {"origin": "literal" if literal else "hit", "evidence_id": eid,
                    "rank": ranks.get(eid)}
            found[eid] = {"steps": steps, "rows": rows, "seed": seed}
        return sorted(found.values(), key=lambda path: (
            path["seed"]["origin"] != "literal", path["seed"]["rank"] or nlq.K + 1,
            path["seed"]["evidence_id"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["ask", "search", "source"])
    cli.add_argument("text")
    cli.add_argument("--expect")
    cli.add_argument("--generation", type=pack.generation)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--no-graph", action="store_true")
    mode.add_argument("--literal-only", action="store_true")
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
                                 literal_only=args.literal_only, backend=repo)
        print(json.dumps(result))
    except Exception as exc:
        print(json.dumps({"status": "error", "type": type(exc).__name__}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
