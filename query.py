#!/usr/bin/env python3
"""
SPARQL CLI Dispatcher — Module 9 Week A Stretch
Dispatches fixed-vocabulary natural-language intents to SPARQL queries
against the publications knowledge graph loaded in Apache Jena Fuseki.
"""

import argparse
import sys
import textwrap
from typing import Optional

import requests

# ── Fuseki endpoint ────────────────────────────────────────────────────────────
FUSEKI_ENDPOINT = "http://localhost:3030/publications/query"
FUSEKI_UPDATE   = "http://localhost:3030/publications/update"   # not used here

# ── Intent registry ────────────────────────────────────────────────────────────
# Each entry: (canonical_key, description, query_type, sparql_string)
# query_type ∈ {"SELECT", "CONSTRUCT", "ASK"}

PREFIXES = """\
PREFIX : <http://aispire.example.org/publications/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""

INTENTS: dict[str, dict] = {

    # ── 1. SELECT — list authors at a venue ────────────────────────────────────
    "list authors at neurips": {
        "description": "List all distinct authors who have a paper at NeurIPS.",
        "query_type":  "SELECT",
        "sparql": PREFIXES + textwrap.dedent("""\
            SELECT DISTINCT ?author WHERE {
                ?paper  :publishedIn  :NeurIPS ;
                        :authoredBy   ?author .
            }
            ORDER BY ?author
        """),
        "result_fn": lambda r: "\n".join(
            row["author"]["value"].split("/")[-1]
            for row in r["results"]["bindings"]
        ),
    },

    # ── 2. SELECT — papers per topic ──────────────────────────────────────────
    "papers per topic": {
        "description": "Count papers grouped by topic.",
        "query_type":  "SELECT",
        "sparql": PREFIXES + textwrap.dedent("""\
            SELECT ?topic (COUNT(?paper) AS ?count) WHERE {
                ?paper :topic ?topic .
            }
            GROUP BY ?topic
            ORDER BY DESC(?count)
        """),
        "result_fn": lambda r: "\n".join(
            "{:<40} {}".format(
                row["topic"]["value"].split("/")[-1],
                row["count"]["value"],
            )
            for row in r["results"]["bindings"]
        ),
    },

    # ── 3. SELECT — top 5 most-cited papers ───────────────────────────────────
    "top 5 cited": {
        "description": "Show the 5 papers with the highest citation count.",
        "query_type":  "SELECT",
        "sparql": PREFIXES + textwrap.dedent("""\
            SELECT ?paper ?citations WHERE {
                ?paper :citationCount ?citations .
            }
            ORDER BY DESC(?citations)
            LIMIT 5
        """),
        "result_fn": lambda r: "\n".join(
            "{:<20} {}".format(
                row["paper"]["value"].split("/")[-1],
                row["citations"]["value"],
            )
            for row in r["results"]["bindings"]
        ),
    },

    # ── 4. SELECT — papers by year ────────────────────────────────────────────
    "papers by year": {
        "description": "Count publications per year.",
        "query_type":  "SELECT",
        "sparql": PREFIXES + textwrap.dedent("""\
            SELECT ?year (COUNT(?paper) AS ?count) WHERE {
                ?paper :year ?year .
            }
            GROUP BY ?year
            ORDER BY ?year
        """),
        "result_fn": lambda r: "\n".join(
            "{:<10} {}".format(
                row["year"]["value"],
                row["count"]["value"],
            )
            for row in r["results"]["bindings"]
        ),
    },

    # ── 5. CONSTRUCT — sub-graph for a specific paper ─────────────────────────
    "construct paper graph": {
        "description": "CONSTRUCT the full RDF sub-graph for :paper001.",
        "query_type":  "CONSTRUCT",
        "sparql": PREFIXES + textwrap.dedent("""\
            CONSTRUCT {
                :paper001 ?predicate ?object .
            }
            WHERE {
                :paper001 ?predicate ?object .
            }
        """),
        "result_fn": lambda r: r,   # raw Turtle/N-Triples string
    },

    # ── 6. ASK — does a high-citation paper exist? ────────────────────────────
    "ask high citation exists": {
        "description": "ASK whether any paper has more than 400 citations.",
        "query_type":  "ASK",
        "sparql": PREFIXES + textwrap.dedent("""\
            ASK {
                ?paper :citationCount ?c .
                FILTER(?c > 400)
            }
        """),
        "result_fn": lambda r: "true" if r.get("boolean") else "false",
    },

    # ── 7. SELECT — venues and their paper counts ─────────────────────────────
    "venues summary": {
        "description": "List every venue together with its paper count.",
        "query_type":  "SELECT",
        "sparql": PREFIXES + textwrap.dedent("""\
            SELECT ?venue (COUNT(?paper) AS ?count) WHERE {
                ?paper :publishedIn ?venue .
            }
            GROUP BY ?venue
            ORDER BY DESC(?count)
        """),
        "result_fn": lambda r: "\n".join(
            "{:<30} {}".format(
                row["venue"]["value"].split("/")[-1],
                row["count"]["value"],
            )
            for row in r["results"]["bindings"]
        ),
    },
}

# ── Normalise user input ───────────────────────────────────────────────────────

def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def _resolve_intent(raw: str) -> Optional[str]:
    """Return the canonical intent key, or None if not found."""
    normalised = _normalise(raw)
    # exact match first
    if normalised in INTENTS:
        return normalised
    # substring / prefix match
    for key in INTENTS:
        if normalised in key or key.startswith(normalised):
            return key
    return None


# ── Query execution ───────────────────────────────────────────────────────────

def _run_query(intent_key: str, endpoint: str = FUSEKI_ENDPOINT) -> str:
    intent  = INTENTS[intent_key]
    sparql  = intent["sparql"]
    qtype   = intent["query_type"]

    if qtype == "CONSTRUCT":
        headers  = {"Accept": "text/turtle"}
        response = requests.post(
            endpoint,
            data={"query": sparql},
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        return intent["result_fn"](response.text)

    elif qtype in ("SELECT", "ASK"):
        headers  = {"Accept": "application/sparql-results+json"}
        response = requests.post(
            endpoint,
            data={"query": sparql},
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        return intent["result_fn"](response.json())

    else:
        raise ValueError(f"Unknown query type: {qtype}")


# ── CLI ───────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    intent_list = "\n".join(
        f"  {k!r:<40} [{v['query_type']}]  {v['description']}"
        for k, v in INTENTS.items()
    )
    parser = argparse.ArgumentParser(
        prog="query.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent("""\
            SPARQL CLI Dispatcher — publications knowledge graph
            ────────────────────────────────────────────────────
            Dispatches a natural-language intent to the matching SPARQL query
            and prints the results to stdout.
        """),
        epilog=textwrap.dedent(f"""\
            Supported intents
            ─────────────────
{intent_list}
        """),
    )
    parser.add_argument(
        "intent",
        metavar="INTENT",
        help='Natural-language intent string (see list below).',
    )
    parser.add_argument(
        "--endpoint",
        default=FUSEKI_ENDPOINT,
        metavar="URL",
        help=f"Fuseki SPARQL endpoint (default: {FUSEKI_ENDPOINT})",
    )
    parser.add_argument(
        "--show-sparql",
        action="store_true",
        help="Print the dispatched SPARQL query before executing.",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args   = parser.parse_args(argv)

    intent_key = _resolve_intent(args.intent)

    if intent_key is None:
        print(f"\n[ERROR] Unknown intent: {args.intent!r}\n", file=sys.stderr)
        parser.print_help(sys.stderr)
        return 2                            # non-zero exit on unknown intent

    if args.show_sparql:
        print("── Dispatched SPARQL ─────────────────────────────────────────")
        print(INTENTS[intent_key]["sparql"])
        print("──────────────────────────────────────────────────────────────")

    try:
        output = _run_query(intent_key, endpoint=args.endpoint)
    except requests.exceptions.ConnectionError:
        print(
            "\n[ERROR] Cannot connect to Fuseki at "
            f"{args.endpoint}\n"
            "        Is the Docker stack running?  docker compose up -d\n",
            file=sys.stderr,
        )
        return 1
    except requests.exceptions.HTTPError as exc:
        print(f"\n[ERROR] Fuseki returned an error: {exc}\n", file=sys.stderr)
        return 1

    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())