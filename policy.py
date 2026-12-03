"""Evidence-based search over a time-versioned policy corpus."""

from dataclasses import dataclass
from datetime import date
from collections import Counter
from math import log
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


def active_clauses(on):
    current = {}
    for clause in CORPUS:
        if clause.effective <= on and (clause.topic not in current or current[clause.topic].effective < clause.effective):
            current[clause.topic] = clause
    return list(current.values())


def rank(question, on, strategy="context"):
    clauses = active_clauses(on)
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
        matched = sorted(query & set(ALIASES[row.topic].split()))
        if strategy == "context":
            score = score * 0.55 + 1.5 * len(matched)
        scores.append((score, sorted(overlap | set(matched) if strategy == "context" else overlap), row))
    return sorted(scores, key=lambda scored: (-scored[0], scored[2].id))


def answer(question, on, strategy="context"):
    rows = rank(question, on, strategy)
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
