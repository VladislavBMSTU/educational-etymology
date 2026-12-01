import csv
from pathlib import Path

CSV_PATH = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "word_family.csv"
)

def search_word_family(word):
    """Находит производные и сложные слова."""

    results = []

    if not CSV_PATH.exists():
        return results

    with open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            if row["target_word"].strip().lower() == word.strip().lower():
                results.append(row)

    return results