"""Evidence-based search over a time-versioned policy corpus."""

from dataclasses import dataclass
from datetime import date
from collections import Counter
from math import log
import json
import re


@dataclass(frozen=True)
class Clause:
    id: str
    topic: str
    effective: date
    body: str


CORPUS = tuple(Clause(id, topic, date.fromisoformat(effective), body) for id, topic, effective, body in [
    ("TR-01.1", "travel", "2024-01-01", "Train and bus reimbursement claims must be submitted within 30 calendar days of return. Attach the ticket receipt and the event identifier."),
    ("TR-01.2", "travel", "2025-07-01", "Train and bus reimbursement claims must be submitted within 45 calendar days of return. Attach the ticket receipt and the event identifier."),
    ("EQ-02.1", "equipment", "2024-01-01", "Borrowed laptops must be returned within 7 calendar days. Extensions are permitted only with a signed checkout note."),
    ("EQ-02.2", "equipment", "2025-04-01", "Borrowed laptops must be returned within 14 calendar days. Extensions are permitted only with a signed checkout note."),
    ("FO-03.1", "food", "2024-01-01", "The reimbursement maximum for meals for evening volunteers is 18 Canadian dollars per person. Itemized restaurant receipts are required."),
    ("FO-03.2", "food", "2026-01-01", "The reimbursement maximum for meals for evening volunteers is 24 Canadian dollars per person. Itemized restaurant receipts are required."),
    ("CA-04.1", "cancellation", "2024-01-01", "Cancel a meeting room booking at least 48 hours before the scheduled start to avoid a cancellation fee."),
    ("CA-04.2", "cancellation", "2025-09-01", "Cancel a meeting room booking at least 24 hours before the scheduled start to avoid a cancellation fee."),
    ("PH-05.1", "photography", "2024-01-01", "Written permission is required before publishing identifiable event photos on a public website. The organizer retains consent for 12 months."),
    ("PH-05.2", "photography", "2026-01-01", "Written permission is required before publishing identifiable event photos on a public website. The organizer retains consent for 18 months."),
    ("ST-06.1", "storage", "2024-01-01", "Unclaimed storage locker items are retained for 30 calendar days. Send the owner written notice before disposing of an item."),
    ("ST-06.2", "storage", "2025-05-01", "Unclaimed storage locker items are retained for 60 calendar days. Send the owner written notice before disposing of an item."),
    ("AC-07.1", "access", "2024-01-01", "Requests for interpreters must reach the accessibility coordinator at least 10 business days before an event. Requests require the venue and requested language."),
    ("AC-07.2", "access", "2025-03-01", "Requests for interpreters must reach the accessibility coordinator at least 5 business days before an event. Requests require the venue and requested language."),
    ("FU-08.1", "funding", "2024-01-01", "The community project microgrant has a spending maximum of 500 Canadian dollars. Keep invoices for one year after submitting the final report."),
    ("FU-08.2", "funding", "2025-10-01", "The community project microgrant has a spending maximum of 750 Canadian dollars. Keep invoices for one year after submitting the final report."),
])

# Domain vocabulary is maintained separately from the versioned source clauses.
ALIASES = {
    "travel": "rail railway fare transit fare reimbursement claim ticket mileage bus train transport",
    "equipment": "computer notebook laptop loan borrowed lend checkout extension equipment",
    "food": "supper dinner catering meal meals food restaurant volunteer reimbursement food allowance",
    "cancellation": "drop withdraw cancel cancellation reserve reservation booking room fee notice",
    "photography": "image images pictures photo photos photography publish website consent release",
    "storage": "locker lockers lost found unclaimed disposal retain belongings property holding",
    "access": "interpretation interpreter interpreters translator translation language accessibility coordinator",
    "funding": "microgrant grant grants funding subsidy award budget sponsorship invoices maximum",
}
STOP = frozenset("a an the for to of is are and after i my we what when how can much many me need do does must before if on at with our any should about".split())


def tokens(value):
    return [word for word in re.findall(r"[a-z]+", value.lower()) if word not in STOP]


def active_clauses(on, corpus=CORPUS):
    current = {}
    for clause in corpus:
        if clause.effective <= on and (clause.topic not in current or current[clause.topic].effective < clause.effective):
            current[clause.topic] = clause
    return list(current.values())


def rank(question, on, strategy="context", corpus=CORPUS, aliases=ALIASES):
    clauses = active_clauses(on, corpus)
    query = set(tokens(question))
    documents = [Counter(tokens(clause.body)) for clause in clauses]
    frequencies = Counter(word for document in documents for word in document)
    average_length = sum(sum(document.values()) for document in documents) / max(len(documents), 1)
    scores = []
    for row, document in zip(clauses, documents):
        overlap = query & document.keys()
        if strategy == "literal":
            score = len(overlap)
        else:
            score = sum(
                log(1 + (len(documents) - frequencies[word] + 0.5) / (frequencies[word] + 0.5))
                * (document[word] * 2.2)
                / (document[word] + 1.2 * (0.25 + 0.75 * sum(document.values()) / average_length))
                for word in overlap
            )
        matched = sorted(query & set(aliases.get(row.topic, '').split()))
        if strategy == "context":
            score = score * 0.55 + 1.5 * len(matched)
        scores.append((score, sorted(overlap | set(matched) if strategy == "context" else overlap), row))
    return sorted(scores, key=lambda scored: (-scored[0], scored[2].id))


def answer(question, on, strategy="context", corpus=CORPUS, aliases=ALIASES):
    rows = rank(question, on, strategy, corpus, aliases)
    if not rows:
        return {"state": "abstained", "reason": "No policy was effective on that date.", "on": on.isoformat()}
    score, matches, chosen = rows[0]
    margin = score - (rows[1][0] if len(rows) > 1 else 0)
    min_score, min_margin = {"context": (3.8, 1.65), "bm25": (1.8, 0.7), "literal": (2, 1)}[strategy]
    if score < min_score or margin < min_margin:
        return {"state": "abstained", "reason": "The question needs a more specific policy topic.", "on": on.isoformat(),
                "margin": round(margin, 3), "candidates": [row.id for _, _, row in rows[:2]]}
    return {"state": "cited", "on": on.isoformat(), "clause": chosen.id, "effective": chosen.effective.isoformat(),
            "excerpt": chosen.body, "score": round(score, 3), "margin": round(margin, 3), "matched_terms": matches}


def load_library(raw):
    if len(raw.encode("utf-8")) > 128_000:
        raise ValueError("The library must be at most 128 KB.")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError("Choose a valid JSON library.") from error
    if not isinstance(data, dict) or not isinstance(data.get("clauses"), list) or not 1 <= len(data["clauses"]) <= 150:
        raise ValueError("A library needs 1–150 clauses.")
    clauses, ids, versions = [], set(), set()
    for row in data["clauses"]:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ("id", "topic", "effective", "body")):
            raise ValueError("Each clause needs a text ID, topic, effective date and body.")
        key, topic, body = row["id"], row["topic"], row["body"].strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}", key) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", topic):
            raise ValueError("A clause ID or topic uses unsupported characters.")
        try:
            effective = date.fromisoformat(row["effective"])
        except ValueError as error:
            raise ValueError("Use ISO effective dates, for example 2025-07-01.") from error
        if not 10 <= len(body) <= 2400 or key in ids or (topic, effective) in versions:
            raise ValueError("Check clause length, duplicate IDs, or repeated dates within a topic.")
        ids.add(key)
        versions.add((topic, effective))
        clauses.append(Clause(key, topic, effective, body))
    aliases = data.get("aliases", {})
    if not isinstance(aliases, dict) or any(
        topic not in {row.topic for row in clauses} or not isinstance(value, str) or len(value) > 320
        for topic, value in aliases.items()
    ):
        raise ValueError("Aliases must map a known topic to space-separated terms.")
    return tuple(clauses), aliases


class BrowserLibrary:
    def __init__(self):
        self.reset()

    def reset(self):
        self.corpus, self.aliases = CORPUS, ALIASES

    def handle(self, action, first, second):
        try:
            if action == "import":
                self.corpus, self.aliases = load_library(first)
                result = {"clauses": len(self.corpus)}
            elif action == "reset":
                self.reset()
                result = {"clauses": len(self.corpus)}
            elif action == "search":
                if not 4 <= len(first.strip()) <= 300:
                    raise ValueError("Provide a question of 4–300 characters and a valid date.")
                on = date.fromisoformat(second)
                strategy = "context" if self.aliases else "literal"
                result = answer(first, on, strategy, self.corpus, self.aliases)
            else:
                raise ValueError("Unknown request.")
        except ValueError as error:
            result = {"error": str(error)}
        return json.dumps(result)
