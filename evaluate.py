"""Compare policy retrieval strategies against fixed question/date pairs."""
import argparse
from datetime import date
import json
from pathlib import Path
from policy import answer

ROOT = Path(__file__).parent


def evaluate():
    cases = json.loads((ROOT / "evaluation-cases.json").read_text())
    results = {}
    for strategy in ("literal", "bm25", "context"):
        rows = []
        for question, on, expected in cases:
            result = answer(question, date.fromisoformat(on), strategy)
            rows.append({"question": question, "on": on, "expected": expected, "actual": result.get("clause")})
        citations = [row for row in rows if row["actual"] is not None]
        correct = sum(row["expected"] == row["actual"] for row in rows)
        errors = sum(row["expected"] != row["actual"] for row in citations)
        results[strategy] = {"cases": len(rows), "correct": correct,
                             "precision_when_cited": round((len(citations) - errors) / max(1, len(citations)), 4),
                             "incorrect_citations": errors, "abstentions": len(rows) - len(citations),
                             "case_results": rows}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    results = evaluate()
    if args.write:
        (ROOT / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n")
    for key, result in results.items():
        print(key, {metric: value for metric, value in result.items() if metric != "case_results"})
