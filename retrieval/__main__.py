"""Worker commands. Administration is never exposed through the reader CLI."""
import argparse
import json
import os

import ingest
from . import search, store


def main():
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="cmd", required=True)
    q = commands.add_parser("search")
    q.add_argument("route", choices=("graph", "lexical", "vector", "fusion"))
    q.add_argument("text")
    q.add_argument("--k", type=int, default=5)
    q.add_argument("--expect")
    question = commands.add_parser("nlq")
    question.add_argument("question")
    question.add_argument("--expect", choices=store.EDITIONS)
    question.add_argument("--generation", type=int)
    question.add_argument("--no-graph", action="store_true")
    question.add_argument("--passages", action="store_true",
                          help="Show reverified search results without selecting an answer")
    source = commands.add_parser("source")
    source.add_argument("edition")
    source.add_argument("evidence_id")
    if os.environ["PGUSER"] == "postgres":
        for command in ("ingest", "project", "index", "reuse", "initialize"):
            commands.add_parser(command)
        pub = commands.add_parser("publish")
        pub.add_argument("edition", choices=store.EDITIONS)
        pub.add_argument("generation", type=int)
    args = cli.parse_args()
    with store.connect() as c:
        match args.cmd:
            case "ingest":
                store.migrate(c)
                store.ingest_batch(c, ingest.project(ingest.ROOT))
                result = {"manifest": store.PIN}
            case "project":
                store.project(c)
                result = {"candidates": list(store.EDITIONS)}
            case "index" | "reuse":
                store.index(c, reuse_only=args.cmd == "reuse")
                result = {"sealed": c.execute("SELECT rel,model FROM seal ORDER BY rel").fetchall()}
            case "initialize" | "publish":
                if args.cmd == "initialize":
                    store.publish(c, "r2", 0)
                elif not store.publish(c, args.edition, args.generation):
                    raise SystemExit("Stale generation or incomplete release")
                result = c.execute("SELECT rel,generation FROM active").fetchone()
                if not result[0]:
                    raise SystemExit("No active release")
            case "nlq":
                from . import nlq
                result = nlq.ask(c, args.question, expect=args.expect, generation=args.generation,
                                 graph=not args.no_graph, passages=args.passages)
            case "search":
                result = search.read(c, args.route, args.text, args.k, args.expect)
            case "source":
                result = search.source(c, args.edition, args.evidence_id)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
