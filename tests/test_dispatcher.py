"""
tests/test_dispatcher.py
─────────────────────────
Unit tests for the SPARQL CLI Dispatcher.

These tests run WITHOUT a live Fuseki instance — all HTTP calls are
intercepted by pytest-mock / unittest.mock so the suite is fully offline.

Coverage
────────
1.  _normalise()               — whitespace collapsing, lowercasing
2.  _resolve_intent()          — exact match, prefix match, unknown
3.  build_parser()             — argument parsing correctness
4.  main() exit codes          — unknown intent → 2, connection error → 1
5.  SPARQL structure checks    — every intent's query contains the
                                 expected keywords for its query type
6.  result_fn smoke tests      — formatters return non-empty strings
                                 given minimal synthetic Fuseki payloads
"""

import sys
import pytest
from unittest.mock import MagicMock, patch

# ── import the module under test ──────────────────────────────────────────────
sys.path.insert(0, ".")
from query import (
    INTENTS,
    _normalise,
    _resolve_intent,
    _run_query,
    build_parser,
    main,
)

import requests


# ═══════════════════════════════════════════════════════════════════════════════
# 1. _normalise
# ═══════════════════════════════════════════════════════════════════════════════

class TestNormalise:
    def test_lowercases(self):
        assert _normalise("List Authors AT NeurIPS") == "list authors at neurips"

    def test_collapses_whitespace(self):
        assert _normalise("  papers   per  topic  ") == "papers per topic"

    def test_already_clean(self):
        assert _normalise("top 5 cited") == "top 5 cited"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. _resolve_intent
# ═══════════════════════════════════════════════════════════════════════════════

class TestResolveIntent:
    def test_exact_match(self):
        assert _resolve_intent("list authors at neurips") == "list authors at neurips"

    def test_case_insensitive(self):
        assert _resolve_intent("Papers Per Topic") == "papers per topic"

    def test_extra_whitespace(self):
        assert _resolve_intent("  top 5  cited  ") == "top 5 cited"

    def test_unknown_returns_none(self):
        assert _resolve_intent("something completely unknown xyz") is None

    def test_all_canonical_keys_resolve(self):
        """Every key in INTENTS must resolve to itself."""
        for key in INTENTS:
            assert _resolve_intent(key) == key, f"Key did not resolve: {key!r}"


# ═══════════════════════════════════════════════════════════════════════════════
# 3. SPARQL structure — every intent carries the right keywords
# ═══════════════════════════════════════════════════════════════════════════════

class TestSparqlStructure:
    """
    We do NOT execute queries — we inspect the SPARQL strings to guarantee
    they satisfy the assignment's query-type coverage requirements.
    """

    def _sparql(self, key: str) -> str:
        return INTENTS[key]["sparql"].upper()

    # — SELECT intents —
    def test_list_authors_is_select(self):
        assert "SELECT" in self._sparql("list authors at neurips")

    def test_list_authors_uses_venue_and_author(self):
        q = self._sparql("list authors at neurips")
        assert ":PUBLISHEDIN" in q and ":AUTHOREDBY" in q

    def test_papers_per_topic_is_select_with_count(self):
        q = self._sparql("papers per topic")
        assert "SELECT" in q and "COUNT" in q and "GROUP BY" in q

    def test_top_5_cited_uses_limit(self):
        q = self._sparql("top 5 cited")
        assert "LIMIT 5" in q

    def test_papers_by_year_groups_by_year(self):
        q = self._sparql("papers by year")
        assert "GROUP BY" in q and ":YEAR" in q

    def test_venues_summary_is_select_with_count(self):
        q = self._sparql("venues summary")
        assert "SELECT" in q and "COUNT" in q

    # — CONSTRUCT intent —
    def test_construct_paper_graph_is_construct(self):
        q = self._sparql("construct paper graph")
        assert "CONSTRUCT" in q

    def test_construct_targets_paper001(self):
        q = self._sparql("construct paper graph")
        assert ":PAPER001" in q

    # — ASK intent —
    def test_ask_high_citation_is_ask(self):
        q = self._sparql("ask high citation exists")
        assert "ASK" in q

    def test_ask_uses_filter(self):
        q = self._sparql("ask high citation exists")
        assert "FILTER" in q

    # — Coverage: at least 1 SELECT, 1 CONSTRUCT, 1 ASK —
    def test_coverage_all_three_types_present(self):
        types = {v["query_type"] for v in INTENTS.values()}
        assert "SELECT"    in types
        assert "CONSTRUCT" in types
        assert "ASK"       in types

    # — Coverage: at least 5 intents —
    def test_at_least_five_intents(self):
        assert len(INTENTS) >= 5


# ═══════════════════════════════════════════════════════════════════════════════
# 4. result_fn smoke tests — formatters work on synthetic payloads
# ═══════════════════════════════════════════════════════════════════════════════

class TestResultFunctions:

    def _make_select_payload(self, bindings: list[dict]) -> dict:
        return {"results": {"bindings": bindings}}

    def test_list_authors_result_fn(self):
        payload = self._make_select_payload([
            {"author": {"value": "http://example.org/pub#author000"}},
            {"author": {"value": "http://example.org/pub#author017"}},
        ])
        out = INTENTS["list authors at neurips"]["result_fn"](payload)
        assert "author000" in out
        assert "author017" in out

    def test_papers_per_topic_result_fn(self):
        payload = self._make_select_payload([
            {"topic": {"value": "http://example.org/pub#topic_vision"}, "count": {"value": "8"}},
            {"topic": {"value": "http://example.org/pub#topic_nlp"},    "count": {"value": "6"}},
        ])
        out = INTENTS["papers per topic"]["result_fn"](payload)
        assert "topic_vision" in out
        assert "8" in out

    def test_top_5_cited_result_fn(self):
        payload = self._make_select_payload([
            {"paper": {"value": "http://example.org/pub#paper063"}, "citations": {"value": "485"}},
        ])
        out = INTENTS["top 5 cited"]["result_fn"](payload)
        assert "paper063" in out
        assert "485" in out

    def test_papers_by_year_result_fn(self):
        payload = self._make_select_payload([
            {"year": {"value": "2022"}, "count": {"value": "12"}},
        ])
        out = INTENTS["papers by year"]["result_fn"](payload)
        assert "2022" in out

    def test_venues_summary_result_fn(self):
        payload = self._make_select_payload([
            {"venue": {"value": "http://example.org/pub#NeurIPS"}, "count": {"value": "30"}},
        ])
        out = INTENTS["venues summary"]["result_fn"](payload)
        assert "NeurIPS" in out

    def test_ask_true(self):
        assert INTENTS["ask high citation exists"]["result_fn"]({"boolean": True}) == "true"

    def test_ask_false(self):
        assert INTENTS["ask high citation exists"]["result_fn"]({"boolean": False}) == "false"

    def test_construct_result_fn_passthrough(self):
        raw = "@prefix : <http://example.org/pub#> .\n:paper001 :title 'Test' ."
        assert INTENTS["construct paper graph"]["result_fn"](raw) == raw


# ═══════════════════════════════════════════════════════════════════════════════
# 5. build_parser
# ═══════════════════════════════════════════════════════════════════════════════

class TestBuildParser:
    def test_parses_intent(self):
        parser = build_parser()
        args = parser.parse_args(["papers per topic"])
        assert args.intent == "papers per topic"

    def test_default_endpoint(self):
        parser = build_parser()
        args = parser.parse_args(["papers per topic"])
        assert args.endpoint == "http://localhost:3030/publications/query"

    def test_custom_endpoint(self):
        parser = build_parser()
        args = parser.parse_args(["papers per topic", "--endpoint", "http://remote:3030/pub/query"])
        assert args.endpoint == "http://remote:3030/pub/query"

    def test_show_sparql_flag(self):
        parser = build_parser()
        args = parser.parse_args(["papers per topic", "--show-sparql"])
        assert args.show_sparql is True

    def test_show_sparql_default_false(self):
        parser = build_parser()
        args = parser.parse_args(["papers per topic"])
        assert args.show_sparql is False


# ═══════════════════════════════════════════════════════════════════════════════
# 6. main() exit codes
# ═══════════════════════════════════════════════════════════════════════════════

class TestMainExitCodes:

    def test_unknown_intent_exits_2(self, capsys):
        """An unrecognised intent must exit with code 2 and print usage."""
        rc = main(["something totally unknown and invalid"])
        assert rc == 2
        captured = capsys.readouterr()
        assert "unknown intent" in captured.err.lower() or "error" in captured.err.lower()

    def test_unknown_intent_prints_help_to_stderr(self, capsys):
        main(["something totally unknown and invalid"])
        captured = capsys.readouterr()
        # build_parser epilog lists supported intents
        assert "usage" in captured.err.lower() or "intent" in captured.err.lower()

    def test_connection_error_exits_1(self, capsys):
        """A Fuseki connection error must exit with code 1."""
        with patch("query.requests.post",
                   side_effect=requests.exceptions.ConnectionError("refused")):
            rc = main(["papers per topic"])
        assert rc == 1
        captured = capsys.readouterr()
        assert "fuseki" in captured.err.lower() or "connect" in captured.err.lower()

    def test_http_error_exits_1(self, capsys):
        """A 4xx/5xx from Fuseki must exit with code 1."""
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("400")
        with patch("query.requests.post", return_value=mock_response):
            rc = main(["papers per topic"])
        assert rc == 1

    def test_known_intent_returns_0_on_success(self, capsys):
        """A successful dispatch must return exit code 0."""
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "results": {
                "bindings": [
                    {"topic": {"value": "http://example.org/pub#topic_nlp"},
                     "count": {"value": "5"}},
                ]
            }
        }
        with patch("query.requests.post", return_value=mock_response):
            rc = main(["papers per topic"])
        assert rc == 0