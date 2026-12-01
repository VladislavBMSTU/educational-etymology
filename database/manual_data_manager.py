
import csv
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent / "data"

MEANINGS_PATH = DATA_DIR / "manual_meanings.csv"
HISTORY_PATH = DATA_DIR / "manual_history.csv"


def read_csv_file(file_path):
    """Считывает CSV-файл и пропускает пустые строки."""

    if not file_path.exists():
        return []

    with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline=""
    ) as file:

        # Пропускаем пустые строки перед заголовком и внутри файла.
        lines = (line for line in file if line.strip())

        reader = csv.DictReader(lines)

        return list(reader)


def search_manual_meanings(word):
    """Находит вручную добавленные значения слова."""

    results = read_csv_file(MEANINGS_PATH)

    return [
        row for row in results
        if row.get("word", "").strip().lower() == word.strip().lower()
    ]


def search_manual_history(word):
    """Находит вручную добавленные исторические формы."""

    results = read_csv_file(HISTORY_PATH)

    return [
        row for row in results
        if row.get("word", "").strip().lower() == word.strip().lower()
    ]

