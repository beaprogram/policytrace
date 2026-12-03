# PolicyTrace

![Verified browser walkthrough](docs/walkthrough.png)

A citation-first natural language search tool for a fictional community centre. Enter a question and the date of the activity. PolicyTrace selects the version effective on that date, returns the original clause with matched terms, or abstains when the evidence is weak or ambiguous.

## Use PolicyTrace online

[Open the public application](https://beaprogram.github.io/policytrace/). The hosted edition runs the same Python ranker inside a WebAssembly worker. It can search the example policy corpus or a local JSON file with your own clauses and effective dates. The file stays in the browser. Download the in-app example to get the format.

The site bundles the pinned [Pyodide 0.29.1 runtime and source release](https://github.com/pyodide/pyodide/releases/tag/0.29.1) with its license.

## Run the HTTP edition locally

Requires Python 3.11 or later. Run `python3 app.py` and open [the local evidence desk](http://127.0.0.1:8761).

1. Select **Rail fare claim** on June 30, 2025. The cited clause says 30 calendar days.
2. Change the date to July 1, 2025 and search again. The effective clause now says 45 calendar days.
3. Select **Out-of-scope question**. The tool asks for a more specific policy topic.

## Retrieval and evaluation

Retrieval ranks the eight active topics using BM25 and maintained domain vocabulary. A minimum score and a margin over the next candidate gate the citation. The response contains a verbatim excerpt, clause ID, effective date, score, and matched terms. Python serves the application and the JSON API without external model services.

On [32 curated synthetic questions](evaluation-cases.json), literal overlap and plain BM25 each matched 27 expected outcomes. The combined ranker matched 32, including eight expected abstentions, with zero incorrect citations. The same fictional domain vocabulary informed the benchmark. Treat these counts as regression evidence for this library. [Per-question results](benchmark.json)

Run `python3 -m unittest -v` for date boundaries, abstention, stored benchmark reproducibility, and real HTTP requests. Run `python3 evaluate.py` to recalculate the comparison.
