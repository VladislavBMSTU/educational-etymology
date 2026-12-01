
import json
import re
import time
from pathlib import Path

import requests

from graph.graph_builder import build_graph
from database.manual_data_manager import (
    search_manual_meanings,
    search_manual_history,
)


# =========================================================
# SETTINGS
# =========================================================

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_PATH = DATA_DIR / "demo_ai_data.json"

DEMO_WORDS = [
    "cat",
    "school",
    "woman",
    "family",
    "make",
    "road",
]

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:7b"

DICTIONARY_API_URL = "https://api.dictionaryapi.dev/api/v2/entries/en/"
DATAMUSE_API_URL = "https://api.datamuse.com/words"

WIKTIONARY_API_URL = "https://en.wiktionary.org/w/api.php"

REQUEST_TIMEOUT = 30

HEADERS = {
    "User-Agent": (
        "EducationalEtymology/1.0 "
        "(educational research project; Python requests)"
    )
}

# Use direct connections instead of the configured system proxy.
DIRECT_SESSION = requests.Session()
DIRECT_SESSION.trust_env = False
DIRECT_SESSION.headers.update(HEADERS)


# =========================================================
# GENERAL HELPERS
# =========================================================

def safe_request_description(response):
    """Return a short error description without printing a full traceback."""
    try:
        return response.text[:200].replace("\n", " ")
    except Exception:
        return "No response details available"


def clean_text(value):
    if not value:
        return ""

    value = str(value)
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def unique_strings(values):
    result = []
    seen = set()

    for value in values:
        value = clean_text(value)

        if not value:
            continue

        key = value.lower()

        if key not in seen:
            seen.add(key)
            result.append(value)

    return result


# =========================================================
# DICTIONARY API
# =========================================================

def get_dictionary_data(word):
    """
    Retrieve definitions from dictionaryapi.dev.
    Returns a list of dictionaries.
    """

    try:
        response = DIRECT_SESSION.get(
            DICTIONARY_API_URL + word,
            timeout=REQUEST_TIMEOUT,
            )

        if response.status_code != 200:
            print(
                "  Dictionary API:",
                response.status_code,
                safe_request_description(response),
            )
            return []

        data = response.json()
        results = []

        for entry in data:
            for meaning in entry.get("meanings", []):
                part_of_speech = meaning.get("partOfSpeech", "")

                for definition in meaning.get("definitions", []):
                    definition_text = definition.get("definition", "")

                    if definition_text:
                        results.append({
                            "part_of_speech": part_of_speech,
                            "definition": definition_text,
                            "source": "Dictionary API",
                        })

        return results

    except requests.RequestException as error:
        print("  Dictionary API error:", error)
        return []

    except (ValueError, TypeError) as error:
        print("  Dictionary API data error:", error)
        return []


# =========================================================
# DATAMUSE API
# =========================================================

def get_datamuse_meanings(word):
    """
    Datamuse can provide short dictionary-style definitions.
    It is used only as a secondary source.
    """

    try:
        response = DIRECT_SESSION.get(
            DATAMUSE_API_URL,
            params={
                "sp": word,
                "md": "d",
                "max": 10,
            },
            timeout=REQUEST_TIMEOUT,
        )

        if response.status_code != 200:
            print(
                "  Datamuse:",
                response.status_code,
                safe_request_description(response),
            )
            return []

        data = response.json()
        results = []

        for item in data:
            for definition in item.get("defs", []):
                if "\t" in definition:
                    part_of_speech, definition_text = definition.split(
                        "\t", 1
                    )
                else:
                    part_of_speech = ""
                    definition_text = definition

                if definition_text:
                    results.append({
                        "part_of_speech": part_of_speech,
                        "definition": definition_text,
                        "source": "Datamuse",
                    })

        return results

    except requests.RequestException as error:
        print("  Datamuse error:", error)
        return []

    except (ValueError, TypeError) as error:
        print("  Datamuse data error:", error)
        return []


# =========================================================
# MANUAL MEANINGS
# =========================================================

def get_manual_meanings(word):
    try:
        rows = search_manual_meanings(word)
        results = []

        for row in rows:
            definition = row.get("meaning", "").strip()

            if definition:
                results.append({
                    "part_of_speech": row.get(
                        "part_of_speech", ""
                    ).strip(),
                    "definition": definition,
                    "source": row.get("source", "Manual data"),
                })

        return results

    except Exception as error:
        print("  Manual meanings error:", error)
        return []


# =========================================================
# MEANING COLLECTION
# =========================================================

def get_meanings(word):
    """
    Priority:
    1. Dictionary API
    2. Datamuse
    3. Manually verified definitions
    """

    results = get_dictionary_data(word)

    if not results:
        results = get_datamuse_meanings(word)

    if not results:
        results = get_manual_meanings(word)

    unique_results = []
    seen = set()

    for item in results:
        definition = clean_text(item.get("definition", ""))
        part_of_speech = clean_text(
            item.get("part_of_speech", "")
        )

        key = definition.lower()

        if definition and key not in seen:
            seen.add(key)

            unique_results.append({
                "part_of_speech": part_of_speech,
                "definition": definition,
                "source": item.get("source", ""),
            })

    return unique_results


# =========================================================
# WIKTIONARY API
# =========================================================

def get_wiktionary_data(word):
    """
    Retrieve the English Wiktionary page wikitext.
    """

    try:
        response = DIRECT_SESSION.get(
            WIKTIONARY_API_URL,
            params={
                "action": "query",
                "format": "json",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
                "titles": word,
                "formatversion": 2,
            },
            timeout=REQUEST_TIMEOUT,
        )

        if response.status_code != 200:
            print(
                "  Wiktionary:",
                response.status_code,
                safe_request_description(response),
            )
            return ""

        data = response.json()
        pages = data.get("query", {}).get("pages", [])

        if not pages:
            return ""

        page = pages[0]

        if page.get("missing"):
            return ""

        revisions = page.get("revisions", [])

        if not revisions:
            return ""

        revision = revisions[0]

        if "slots" in revision:
            return revision["slots"]["main"].get("content", "")

        return revision.get("content", "")

    except requests.RequestException as error:
        print("  Wiktionary error:", error)
        return ""

    except (ValueError, KeyError, TypeError) as error:
        print("  Wiktionary data error:", error)
        return ""


# =========================================================
# WIKTIONARY TEXT PROCESSING
# =========================================================

def extract_english_section(wikitext):
    """
    Extract the English section from Wiktionary.
    """

    if not wikitext:
        return ""

    match = re.search(
        r"(?m)^==\s*English\s*==\s*$",
        wikitext,
    )

    if not match:
        return ""

    start = match.end()

    next_section = re.search(
        r"(?m)^==[^=].*?==\s*$",
        wikitext[start:],
    )

    if next_section:
        end = start + next_section.start()
        return wikitext[start:end]

    return wikitext[start:]


def extract_etymology_sections(wikitext):
    """
    Extract Etymology sections from the English Wiktionary entry.

    Multiple etymology sections may represent different senses
    or historical explanations, so they are kept separately.
    """

    english_text = extract_english_section(wikitext)

    if not english_text:
        return []

    heading_pattern = re.compile(
        r"(?m)^(={3,5})\s*Etymology(?:\s+\d+)?\s*\1\s*$"
    )

    matches = list(heading_pattern.finditer(english_text))

    # Fallback for entries with slightly different heading markup.
    if not matches:
        matches = list(
            re.finditer(
                r"(?m)^={3,5}\s*Etymology(?:\s+\d+)?\s*={3,5}\s*$",
                english_text,
            )
        )

    results = []

    for index, match in enumerate(matches):
        start = match.end()

        next_heading = re.search(
            r"(?m)^={3,5}[^=].*?={3,5}\s*$",
            english_text[start:],
        )

        if next_heading:
            end = start + next_heading.start()
        else:
            end = len(english_text)

        section_text = english_text[start:end].strip()

        if section_text:
            results.append(section_text)

    return results


def clean_wikitext(text):
    """
    Convert basic Wiktionary markup into readable text.
    This is a lightweight cleaner, not a full wikitext parser.
    """

    if not text:
        return ""

    text = re.sub(
        r"<ref[^>]*>.*?</ref>",
        "",
        text,
        flags=re.DOTALL,
    )

    text = re.sub(
        r"<ref[^/]*/>",
        "",
        text,
    )

    text = re.sub(
        r"<!--.*?-->",
        "",
        text,
        flags=re.DOTALL,
    )

    # Remove templates, including nested templates.
    for _ in range(8):
        updated = re.sub(
            r"\{\{[^{}]*\}\}",
            "",
            text,
        )

        if updated == text:
            break

        text = updated

    # Convert internal links.
    text = re.sub(
        r"\[\[([^|\]]+)\|([^\]]+)\]\]",
        r"\2",
        text,
    )

    text = re.sub(
        r"\[\[([^\]]+)\]\]",
        r"\1",
        text,
    )

    # Remove external link markup.
    text = re.sub(
        r"\[(https?://\S+)\s+([^\]]+)\]",
        r"\2",
        text,
    )

    text = re.sub(
        r"\[https?://[^\]]+\]",
        "",
        text,
    )

    text = re.sub(r"'''''", "", text)
    text = re.sub(r"'''", "", text)
    text = re.sub(r"''", "", text)

    text = re.sub(r"^\*+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)

    text = re.sub(r"\s+", " ", text)

    return text.strip()


# =========================================================
# MANUAL HISTORICAL DATA
# =========================================================

def get_manual_history(word):
    try:
        rows = search_manual_history(word)
        results = []

        for row in rows:
            results.append({
                "historical_form": row.get(
                    "historical_form", ""
                ).strip(),
                "language": row.get("language", "").strip(),
                "relation": row.get("relation", "").strip(),
                "period": row.get("period", "").strip(),
                "source": row.get("source", "").strip(),
                "notes": row.get("notes", "").strip(),
            })

        return results

    except Exception as error:
        print("  Manual history error:", error)
        return []


# =========================================================
# GRAPH EVIDENCE
# =========================================================

def get_graph_evidence(word):
    """
    Convert the graph into a compact JSON-compatible structure.
    """

    try:
        graph = build_graph(word, max_depth=2)

        if graph is None:
            return {
                "nodes": [],
                "edges": [],
            }

        nodes = []
        edges = []

        if hasattr(graph, "nodes") and hasattr(graph, "edges"):
            for node, attributes in graph.nodes(data=True):
                nodes.append({
                    "id": str(node),
                    "label": str(
                        attributes.get("label", node)
                    ),
                    "language": str(
                        attributes.get("language", "")
                    ),
                    "relation": str(
                        attributes.get("relation", "")
                    ),
                    "type": str(
                        attributes.get("type", "")
                    ),
                })

            for source, target, attributes in graph.edges(data=True):
                edges.append({
                    "source": str(source),
                    "target": str(target),
                    "relation": str(
                        attributes.get("relation", "")
                    ),
                })

        return {
            "nodes": nodes,
            "edges": edges,
        }

    except Exception as error:
        print("  Graph evidence error:", error)

        return {
            "nodes": [],
            "edges": [],
        }


# =========================================================
# OLLAMA
# =========================================================

def build_prompt(
        word,
        meanings,
        etymology_sections,
        manual_history,
        graph_evidence,
):
    meaning_text = json.dumps(
        meanings,
        ensure_ascii=False,
        indent=2,
    )

    history_text = json.dumps(
        manual_history,
        ensure_ascii=False,
        indent=2,
    )

    graph_text = json.dumps(
        graph_evidence,
        ensure_ascii=False,
        indent=2,
    )

    etymology_text = "\n\n".join(
        clean_wikitext(section)
        for section in etymology_sections
    )

    if not etymology_text:
        etymology_text = "No Wiktionary etymology text retrieved."

    if not meanings:
        meaning_text = "No reliable dictionary definitions retrieved."

    if not manual_history:
        history_text = "No manually recorded historical forms."

    return f"""
You are an academic assistant for a university-level
English historical lexicology teaching application.

Analyse the English word: "{word}"

Use ONLY the evidence supplied below.

DICTIONARY DEFINITIONS:
{meaning_text}

WIKTIONARY ETYMOLOGY TEXT:
{etymology_text}

MANUALLY RECORDED HISTORICAL FORMS:
{history_text}

ETYMOLOGICAL GRAPH DATA:
{graph_text}

IMPORTANT ACADEMIC RULES:

1. Do not invent historical forms, dates, languages, roots,
   sound changes, borrowing routes, or relationships.

2. A graph connection alone is not sufficient proof of
   a historical relationship. Treat graph data as supporting
   evidence, not as an authoritative explanation.

3. Distinguish historical etymology from modern word formation.
   A modern derivative or compound is not automatically
   an ancestor of the target word.

4. Do not invent dictionary definitions when none are supplied.
   If no reliable meaning evidence is available, return
   an empty meaning array.

5. Do not confuse a cognate, a derived word, a borrowed word,
   and a historical form.

6. If the evidence is incomplete or contradictory, say so.
   Do not fill gaps with guesses.

7. Preserve historical spelling and Unicode characters exactly.
   Do not transliterate characters or replace them with
   approximate spellings.

8. If several Etymology sections are supplied, do not assume
   that they all describe the same sense of the word.

9. Keep explanations concise, clear, and suitable for
   an English teacher demonstrating historical lexicology.

Return ONLY valid JSON. Do not use Markdown fences.

Use exactly this structure:

{{
  "meaning": [
    {{
      "part_of_speech": "noun",
      "definition": "Definition supported by the supplied evidence"
    }}
  ],
  "etymology": "A concise explanation supported by the evidence.",
  "origin": "The earliest supported source language or form.",
  "uncertainty": "What remains uncertain or insufficiently documented.",
  "evidence_note": "A short note explaining which supplied sources support the analysis."
}}

If a field cannot be supported by the supplied evidence,
use an empty string. If no meaning is supported, use [].
"""


def extract_json_response(response_text):
    """
    Parse JSON returned by Ollama, including responses
    accidentally wrapped in Markdown code fences.
    """

    if not response_text:
        raise ValueError("Ollama returned an empty response.")

    text = response_text.strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or end <= start:
        raise ValueError("No valid JSON object found in Ollama response.")

    return json.loads(text[start:end + 1])


def get_ai_analysis(
        word,
        meanings,
        etymology_sections,
        manual_history,
        graph_evidence,
):
    prompt = build_prompt(
        word,
        meanings,
        etymology_sections,
        manual_history,
        graph_evidence,
    )

    try:
        response = DIRECT_SESSION.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a careful academic etymology "
                            "assistant. Never invent evidence."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                "format": "json",
                "stream": False,
                "options": {
                    "temperature": 0.1,
                },
            },
            timeout=300,
        )

        response.raise_for_status()

        data = response.json()

        response_text = data.get(
            "message", {}
        ).get("content", "")

        result = extract_json_response(response_text)

        return validate_ai_result(
            result,
            meanings,
        )

    except requests.RequestException as error:
        print("  Ollama connection error:", error)
        return empty_ai_result()

    except (ValueError, TypeError, KeyError) as error:
        print("  Ollama response error:", error)
        return empty_ai_result()


# =========================================================
# AI RESULT VALIDATION
# =========================================================

def empty_ai_result():
    return {
        "meaning": [],
        "etymology": "",
        "origin": "",
        "uncertainty": "Insufficient evidence for a reliable analysis.",
        "evidence_note": "",
    }


def validate_ai_result(result, source_meanings):
    """
    Basic validation:
    - ensure all expected fields exist;
    - prevent the model from creating definitions when
      no dictionary evidence was retrieved;
    - keep the result JSON-compatible.
    """

    if not isinstance(result, dict):
        return empty_ai_result()

    meanings = result.get("meaning", [])

    if not source_meanings:
        meanings = []

    if not isinstance(meanings, list):
        meanings = []

    validated_meanings = []

    for item in meanings:
        if not isinstance(item, dict):
            continue

        definition = clean_text(
            item.get("definition", "")
        )

        part_of_speech = clean_text(
            item.get("part_of_speech", "")
        )

        if definition:
            validated_meanings.append({
                "part_of_speech": part_of_speech,
                "definition": definition,
            })

    return {
        "meaning": validated_meanings,
        "etymology": clean_text(
            result.get("etymology", "")
        ),
        "origin": clean_text(
            result.get("origin", "")
        ),
        "uncertainty": clean_text(
            result.get("uncertainty", "")
        ),
        "evidence_note": clean_text(
            result.get("evidence_note", "")
        ),
    }


# =========================================================
# GENERATE ONE WORD
# =========================================================

def generate_word_data(word):
    print("\n" + "=" * 60)
    print("WORD:", word.upper())
    print("=" * 60)

    print("Retrieving dictionary definitions...")
    meanings = get_meanings(word)
    print("  Definitions found:", len(meanings))

    print("Retrieving Wiktionary information...")
    wikitext = get_wiktionary_data(word)
    etymology_sections = extract_etymology_sections(wikitext)

    print(
        "  Etymology sections found:",
        len(etymology_sections),
    )

    print("Retrieving manually recorded historical forms...")
    manual_history = get_manual_history(word)
    print("  Historical forms found:", len(manual_history))

    print("Building graph evidence...")
    graph_evidence = get_graph_evidence(word)

    print(
        "  Graph nodes:",
        len(graph_evidence["nodes"]),
    )

    print("Analysing the word with local AI...")
    ai_result = get_ai_analysis(
        word,
        meanings,
        etymology_sections,
        manual_history,
        graph_evidence,
    )

    return {
        "word": word,
        "meaning": ai_result["meaning"],
        "etymology": ai_result["etymology"],
        "origin": ai_result["origin"],
        "uncertainty": ai_result["uncertainty"],
        "evidence_note": ai_result["evidence_note"],
        "sources": {
            "dictionary": meanings,
            "wiktionary_etymology": [
                clean_wikitext(section)
                for section in etymology_sections
            ],
            "manual_history": manual_history,
            "graph": graph_evidence,
        },
        "generated_with": OLLAMA_MODEL,
    }


# =========================================================
# MAIN
# =========================================================

def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("EDUCATIONAL ETYMOLOGY")
    print("DEMO DATA GENERATOR")
    print("=" * 60)

    print("\nChecking Ollama...")

    try:
        response = DIRECT_SESSION.get(
            "http://localhost:11434/api/tags",
            timeout=10,
        )

        response.raise_for_status()

        models = response.json().get("models", [])

        model_names = [
            item.get("name", "")
            for item in models
        ]

        if not any(
                name == OLLAMA_MODEL
                or name.startswith(OLLAMA_MODEL + ":")
                for name in model_names
        ):
            print(
                "\nERROR: Model",
                OLLAMA_MODEL,
                "was not found in Ollama.",
            )
            print("Available models:", model_names)
            return

        print("Ollama connection: OK")
        print("Model:", OLLAMA_MODEL)

    except requests.RequestException as error:
        print("\nERROR: Cannot connect to Ollama.")
        print(error)
        print("Make sure Ollama is running.")
        return

    print("\nChecking Wiktionary connection...")

    try:
        response = DIRECT_SESSION.get(
            WIKTIONARY_API_URL,
            params={
                "action": "query",
                "format": "json",
            },
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()
        print("Wiktionary connection: OK")

    except requests.RequestException as error:
        print("Wiktionary connection error:", error)
        print("The generator will continue, but Wiktionary data may be empty.")

    all_results = {}

    for index, word in enumerate(DEMO_WORDS, start=1):
        print(
            "\nPROCESSING WORD",
            index,
            "OF",
            len(DEMO_WORDS),
        )

        try:
            all_results[word] = generate_word_data(word)

        except Exception as error:
            print("ERROR while processing", word, ":", error)

            all_results[word] = {
                "word": word,
                **empty_ai_result(),
                "sources": {
                    "dictionary": [],
                    "wiktionary_etymology": [],
                    "manual_history": [],
                    "graph": {
                        "nodes": [],
                        "edges": [],
                    },
                },
                "generated_with": OLLAMA_MODEL,
            }

        # Short pause between words.
        time.sleep(1)

    temporary_path = OUTPUT_PATH.with_suffix(".tmp")

    try:
        with open(
                temporary_path,
                "w",
                encoding="utf-8",
        ) as file:
            json.dump(
                all_results,
                file,
                ensure_ascii=False,
                indent=4,
            )

        temporary_path.replace(OUTPUT_PATH)

    except Exception as error:
        print("\nERROR: Could not save JSON file.")
        print(error)
        return

    print("\n" + "=" * 60)
    print("SUCCESS!")
    print("=" * 60)

    print("Words generated:", len(all_results))
    print("Output file:", OUTPUT_PATH)

    print("\nSUMMARY")

    for word, data in all_results.items():
        print("\n" + word.upper())
        print(
            "  Definitions:",
            len(data.get("meaning", [])),
        )
        print(
            "  Etymology:",
            "available" if data.get("etymology") else "not available",
        )
        print(
            "  Origin:",
            "available" if data.get("origin") else "not available",
        )
        print(
            "  Wiktionary sections:",
            len(
                data.get("sources", {}).get(
                    "wiktionary_etymology", []
                )
            ),
        )

    print("\nThe demo data file is ready for inspection.")


if __name__ == "__main__":
    main()
