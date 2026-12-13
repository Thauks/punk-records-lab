"""Small vocabulary diagnostic kept separate from the scale benchmark."""

from punk_records.fixture import at, fact, ident, sample
from punk_records.model import validate
from punk_records.query import Index


def evaluate():
    rows = validate(sample())
    idx = Index(rows, "fixture", dict.fromkeys(rows, "fixture"), at)
    idx.select("assistant-demo")
    cases = {
        "predicate": ["meeting day", "meeting_day"],
        "paraphrase": [
            "which weekday",
            "when do we meet",
            "Which day is our weekly sync?",
            "What weekday is the team gathering?",
        ],
        "absent": ["departure", "address", "when do we meet in Paris?"],
        "restricted": ["reason", "sibling"],
    }
    try:
        for label, questions in cases.items():
            expected = [] if label in ("absent", "restricted") else [ident(2)]
            correct = sum([i for i, _ in idx.search(q)] == expected for q in questions)
            print(label, correct, "/", len(questions))
    finally:
        idx.close()


def ranking():
    """Compare the old field ordering with question ranking on the same view."""
    source, grant = sample()[:2]
    cases = [
        ("Launch Monday", "When will we ship?"),
        ("Database SQLite", "Which DB?"),
        ("Due Friday", "What deadline?"),
        ("Format Markdown", "Which filetype?"),
        ("License Apache", "What license?"),
        ("Region Zurich", "Which region?"),
    ]
    facts = [
        fact(
            100 + i,
            text,
            predicate="decision",
            subject=ident(200 + i),
            policy_id=grant.id,
        )
        for i, (text, _) in enumerate(cases)
    ]
    rows = validate([source, grant, *facts])
    idx = Index(rows, "fixture", dict.fromkeys(rows, "fixture"), at)
    try:
        idx.select("assistant-demo")
        baseline = idx.by_predicate("decision")
        scores = []
        for text, question in cases:
            ranked = idx.ranked("Atlas", "decision", question)
            scores.append(
                next(n for n, (_, value) in enumerate(ranked, 1) if value == text)
            )
        print(
            "field-only first",
            sum(baseline[0][1] == text for text, _ in cases),
            "/",
            len(cases),
        )
        print("ranked first", scores.count(1), "/", len(cases))
        print("ranked top three", sum(n <= 3 for n in scores), "/", len(cases))
    finally:
        idx.close()


if __name__ == "__main__":
    evaluate()
    ranking()
