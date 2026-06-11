# SPARQL CLI Dispatcher

> **Module 9 Week A — Stretch (Honors Track)**  
> AI.SPIRE Applied AI Programme — LevelUp Economy / Istidama Consulting

A command-line tool that accepts a fixed-vocabulary natural-language **intent** and dispatches it to the matching SPARQL query against the *publications* knowledge graph hosted in Apache Jena Fuseki.  
This is a minimum-viable NL → formal-query reduction, and a preview of the Week B integrated pipeline.

---

## Repository structure

```
sparql-cli-dispatcher/
├── data/
│   └── publications.ttl    ← RDF dataset (reused from Integration 9A)
├── tests/
│   ├── __init__.py
│   └── test_dispatcher.py  ← 38 offline unit tests
├── conftest.py
├── docker-compose.yml      ← Apache Jena Fuseki stack
├── load_data.py            ← one-time dataset loader
├── query.py                ← CLI dispatcher
└── requirements.txt
```

---

## Quick start

```bash
# 1. Clone and enter the repo
git clone https://github.com/<your-handle>/sparql-cli-dispatcher.git
cd sparql-cli-dispatcher

# 2. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt

# 3. Start Fuseki
docker compose up -d

# 4. Load the dataset (one-time — repeat after every docker compose down)
python load_data.py

# 5. Run a query
python query.py "list authors at neurips"
python query.py "papers per topic"
python query.py "top 5 cited"
python query.py "papers by year"
python query.py "venues summary"
python query.py "ask high citation exists"
python query.py "construct paper graph"
```

---

## Intent → SPARQL mapping

| # | Intent string | Query type | SPARQL pattern | What it returns |
|---|---------------|:----------:|----------------|-----------------|
| 1 | `list authors at neurips` | `SELECT` | `?paper :publishedIn :NeurIPS ; :authoredBy ?author` | Distinct authors with a NeurIPS paper, ordered alphabetically |
| 2 | `papers per topic` | `SELECT` | `COUNT(?paper) … GROUP BY ?topic ORDER BY DESC` | Every topic with its paper count, descending |
| 3 | `top 5 cited` | `SELECT` | `ORDER BY DESC(?citations) LIMIT 5` | Top 5 papers by citation count |
| 4 | `papers by year` | `SELECT` | `COUNT(?paper) … GROUP BY ?year ORDER BY ?year` | Publication counts per year, ascending |
| 5 | `construct paper graph` | `CONSTRUCT` | `CONSTRUCT { :paper001 ?p ?o } WHERE { :paper001 ?p ?o }` | Full RDF sub-graph of `:paper001` as Turtle |
| 6 | `ask high citation exists` | `ASK` | `ASK { ?paper :citationCount ?c . FILTER(?c > 400) }` | `true` / `false` — whether any paper exceeds 400 citations |
| 7 | `venues summary` | `SELECT` | `COUNT(?paper) … GROUP BY ?venue ORDER BY DESC` | Every venue with its paper count, descending |

---

## CLI reference

```
usage: query.py [-h] [--endpoint URL] [--show-sparql] INTENT

positional arguments:
  INTENT          Natural-language intent string (see table above)

options:
  -h, --help      show this help message and exit
  --endpoint URL  Fuseki SPARQL endpoint
                  (default: http://localhost:3030/publications/query)
  --show-sparql   Print the dispatched SPARQL query before executing
```

---

## Example session

Results are from a live run against the full `publications.ttl` dataset.

```
$ python query.py "list authors at neurips"
author000
author001
author004
author005
author022
author035
author039
author042
author044
author046
author055
author077
author086
author090
author100
author107
author111

$ python query.py "papers per topic"
topic_vision-transformers                8
topic_language-models                    6
topic_knowledge-graphs                   5
topic_multimodal                         5
topic_self-supervised                    5
topic_diffusion                          4
topic_fairness                           4
topic_federated-learning                 4
topic_information-retrieval              4
topic_reinforcement-learning             4
topic_speech                             4
topic_translation                        4
topic_embeddings                         3
topic_question-answering                 3
topic_summarization                      3
topic_graph-neural-nets                  2
topic_interpretability                   2
topic_ner                                2
topic_rag                                2
topic_recommender-systems                2
topic_attention                          1
topic_dialogue                           1
topic_robotics                           1
topic_transformers                       1

$ python query.py "top 5 cited"
paper063             485
paper043             475
paper004             473
paper007             470
paper048             470

$ python query.py "papers by year"
2018       6
2019       13
2020       14
2021       14
2022       11
2023       10
2024       12

$ python query.py "construct paper graph"
PREFIX :     <http://aispire.example.org/publications/>
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

:paper001  rdf:type     :Paper;
        rdfs:label      "Paper 001";
        :authoredBy     :author001 , :author000;
        :citationCount  341;
        :publishedIn    :NeurIPS;
        :topic          :topic_question-answering;
        :year           2019 .

$ python query.py "ask high citation exists"
true

$ python query.py "venues summary"
NeurIPS                        15
ACL                            12
ESWC                           4
AISTATS2                       3
ICASSP                         3
ICRA                           3
InterSpeech                    3
TACL                           3
WWW                            3
...

$ python query.py "unknown intent"
[ERROR] Unknown intent: 'unknown intent'

usage: query.py [-h] [--endpoint URL] [--show-sparql] INTENT
...
Supported intents
─────────────────
'list authors at neurips'   [SELECT]   List all distinct authors who have a paper at NeurIPS.
'papers per topic'          [SELECT]   Count papers grouped by topic.
'top 5 cited'               [SELECT]   Show the 5 papers with the highest citation count.
'papers by year'            [SELECT]   Count publications per year.
'construct paper graph'     [CONSTRUCT] CONSTRUCT the full RDF sub-graph for :paper001.
'ask high citation exists'  [ASK]      ASK whether any paper has more than 400 citations.
'venues summary'            [SELECT]   List every venue together with its paper count.
```

---

## Running the tests

The test suite is fully **offline** — no Fuseki instance required. All HTTP calls are intercepted by `unittest.mock`.

```bash
pytest tests/ -v
```

Expected output:

```
collected 38 items

tests/test_dispatcher.py::TestNormalise::test_lowercases                         PASSED
tests/test_dispatcher.py::TestNormalise::test_collapses_whitespace               PASSED
tests/test_dispatcher.py::TestNormalise::test_already_clean                      PASSED
tests/test_dispatcher.py::TestResolveIntent::test_exact_match                    PASSED
tests/test_dispatcher.py::TestResolveIntent::test_case_insensitive               PASSED
tests/test_dispatcher.py::TestResolveIntent::test_extra_whitespace               PASSED
tests/test_dispatcher.py::TestResolveIntent::test_unknown_returns_none           PASSED
tests/test_dispatcher.py::TestResolveIntent::test_all_canonical_keys_resolve     PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_list_authors_is_select       PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_list_authors_uses_venue_and_author PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_papers_per_topic_is_select_with_count PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_top_5_cited_uses_limit       PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_papers_by_year_groups_by_year PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_venues_summary_is_select_with_count PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_construct_paper_graph_is_construct PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_construct_targets_paper001   PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_ask_high_citation_is_ask     PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_ask_uses_filter              PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_coverage_all_three_types_present PASSED
tests/test_dispatcher.py::TestSparqlStructure::test_at_least_five_intents        PASSED
tests/test_dispatcher.py::TestResultFunctions::test_list_authors_result_fn       PASSED
tests/test_dispatcher.py::TestResultFunctions::test_papers_per_topic_result_fn   PASSED
tests/test_dispatcher.py::TestResultFunctions::test_top_5_cited_result_fn        PASSED
tests/test_dispatcher.py::TestResultFunctions::test_papers_by_year_result_fn     PASSED
tests/test_dispatcher.py::TestResultFunctions::test_venues_summary_result_fn     PASSED
tests/test_dispatcher.py::TestResultFunctions::test_ask_true                     PASSED
tests/test_dispatcher.py::TestResultFunctions::test_ask_false                    PASSED
tests/test_dispatcher.py::TestResultFunctions::test_construct_result_fn_passthrough PASSED
tests/test_dispatcher.py::TestBuildParser::test_parses_intent                    PASSED
tests/test_dispatcher.py::TestBuildParser::test_default_endpoint                 PASSED
tests/test_dispatcher.py::TestBuildParser::test_custom_endpoint                  PASSED
tests/test_dispatcher.py::TestBuildParser::test_show_sparql_flag                 PASSED
tests/test_dispatcher.py::TestBuildParser::test_show_sparql_default_false        PASSED
tests/test_dispatcher.py::TestMainExitCodes::test_unknown_intent_exits_2         PASSED
tests/test_dispatcher.py::TestMainExitCodes::test_unknown_intent_prints_help_to_stderr PASSED
tests/test_dispatcher.py::TestMainExitCodes::test_connection_error_exits_1       PASSED
tests/test_dispatcher.py::TestMainExitCodes::test_http_error_exits_1             PASSED
tests/test_dispatcher.py::TestMainExitCodes::test_known_intent_returns_0_on_success PASSED

========================= 38 passed in 0.42s =========================
```

---

## Design notes

### Intent resolution

`_resolve_intent()` applies a two-pass strategy:

1. **Exact match** — after normalisation (lowercase + whitespace collapse).
2. **Substring / prefix match** — e.g. `"top 5"` resolves to `"top 5 cited"`.

This gives the tool slight flexibility without a full NLU pipeline, which is intentional: the assignment spec calls for a *fixed-vocabulary* dispatcher, not open-ended understanding. Week B introduces embedding-based matching over this same intent registry.

### SPARQL serialisation by query type

The dispatcher sets the `Accept` header based on query type so Fuseki returns the correct serialisation without extra parsing:

| Query type | Accept header | Response format |
|:----------:|---------------|-----------------|
| `SELECT` | `application/sparql-results+json` | JSON bindings |
| `ASK` | `application/sparql-results+json` | JSON boolean |
| `CONSTRUCT` | `text/turtle` | Raw Turtle string |

### Error handling

| Condition | Exit code | Behaviour |
|-----------|:---------:|-----------|
| Unknown intent | `2` | Prints `[ERROR]` + full usage banner to stderr |
| Fuseki unreachable | `1` | Prints connection error with `docker compose up -d` hint |
| HTTP 4xx / 5xx from Fuseki | `1` | Prints the HTTP error message |
| Successful query | `0` | Prints results to stdout |

### Relationship to Integration 9A

The SPARQL queries from Integration 9A serve as the **backing queries** for this dispatcher. The new work in this repo is entirely in the dispatcher layer: intent registry, CLI argument parsing (`argparse`), per-intent result formatters, structured error handling, and an offline test suite covering 38 cases. The `publications.ttl` dataset and Fuseki `docker-compose.yml` are reused unchanged.

### Non-goals

- No fuzzy / embedding-based intent matching (Week B).
- No write operations — the tool is strictly read-only against the SPARQL query endpoint.