#!/usr/bin/env python3
"""search_corpus: command-line client for the host-side retrieval server.

Installed into the sandbox for agents without a native MCP client (terminus-2).
Standard library only. Reads its endpoint from /opt/retrieval/config.json
(written by retrieval.harbor_agents), which holds the proxy URL, a per-run
proxy token (it can only call search) and the trial tag. The Pinecone key never
enters the sandbox.

    search_corpus "how did agents handle the changelog format" -k 5
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

CONFIG_PATH = "/opt/retrieval/config.json"


def main() -> int:
    p = argparse.ArgumentParser(prog="search_corpus", description="Semantic search over past agent trajectories.")
    p.add_argument("query", nargs="+", help="natural-language query")
    p.add_argument("-k", type=int, default=8, help="number of chunks to return (1-20, default 8)")
    p.add_argument("--json", action="store_true", help="print raw JSON results")
    p.add_argument("--config", default=CONFIG_PATH, help=argparse.SUPPRESS)
    args = p.parse_args()

    with open(args.config) as fh:
        cfg = json.load(fh)
    body = json.dumps({"query": " ".join(args.query), "k": args.k}).encode()
    req = urllib.request.Request(
        cfg["url"].rstrip("/") + "/search",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['token']}",
            "X-Retrieval-Trial": cfg.get("trial_id", ""),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        print(f"search_corpus: HTTP {exc.code}: {exc.read().decode(errors='replace')[:500]}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"search_corpus: cannot reach retrieval server: {exc.reason}", file=sys.stderr)
        return 1
    print(json.dumps(data["results"], indent=1) if args.json else data["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
