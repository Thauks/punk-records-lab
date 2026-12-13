"""Small vocabulary diagnostic kept separate from the scale benchmark."""

from punk_records.fixture import at, ident, sample
from punk_records.model import validate
from punk_records.query import Index


def evaluate():
    rows = validate(sample())
    idx = Index(rows, "fixture", dict.fromkeys(rows, "fixture"), at)
    idx.select("assistant-demo")
    cases = {
        "predicate": ["meeting day", "meeting_day"],
        "paraphrase": ["which weekday", "when do we meet"],
        "absent": ["departure", "address"],
        "restricted": ["reason", "sibling"],
    }
    try:
        for label, questions in cases.items():
            expected = [] if label in ("absent", "restricted") else [ident(2)]
            correct = sum([i for i, _ in idx.search(q)] == expected for q in questions)
            print(label, correct, "/", len(questions))
    finally:
        idx.close()


if __name__ == "__main__":
    evaluate()
