
import html
import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from graph.graph_builder import build_graph
from visualizer.visualizer import create_visualization
from database.db_manager import search_additional_relations
from database.manual_data_manager import search_manual_meanings
from database.manual_data_manager import search_manual_history


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Educational Etymology",
    page_icon="📚",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent
DEMO_DATA_PATH = BASE_DIR / "data" / "demo_ai_data.json"

DEMO_WORDS = [
    "cat",
    "school",
    "woman",
    "make",
    "road"
]


# =========================================================
# LOAD PREGENERATED DEMONSTRATION DATA
# =========================================================

@st.cache(ttl=3600)
def load_demo_data():

    if not DEMO_DATA_PATH.exists():
        return {}

    try:
        with open(
                DEMO_DATA_PATH,
                "r",
                encoding="utf-8-sig"
        ) as file:
            data = json.load(file)

        return data

    except (OSError, ValueError, TypeError):
        return {}


def get_word_record(data, word):

    if not isinstance(data, dict):
        return {}

    if isinstance(data.get(word), dict):
        return data[word]

    words_data = data.get("words")

    if isinstance(words_data, dict):
        if isinstance(words_data.get(word), dict):
            return words_data[word]

    if isinstance(data, list):

        for item in data:

            if (
                    isinstance(item, dict)
                    and str(item.get("word", "")).lower() == word
            ):
                return item

    return {}


def get_ai_record(record):

    if not isinstance(record, dict):
        return {}

    possible_keys = [
        "ai_data",
        "ai_analysis",
        "analysis",
        "result",
        "generated"
    ]

    for key in possible_keys:

        value = record.get(key)

        if isinstance(value, dict):
            return value

    return record


def clean_text(value):

    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    return str(value).strip()


# =========================================================
# MEANINGS
# =========================================================

def get_meanings(record, ai_data, word):

    meanings = []

    ai_meanings = ai_data.get("meaning", [])

    if isinstance(ai_meanings, list):

        for item in ai_meanings:

            if not isinstance(item, dict):
                continue

            definition = clean_text(
                item.get("definition", "")
            )

            if not definition:
                continue

            meanings.append({
                "part_of_speech": clean_text(
                    item.get("part_of_speech", "")
                ),
                "definition": definition,
                "source": "Demonstration data"
            })

    if meanings:
        return meanings

    stored_meanings = record.get(
        "dictionary_meanings",
        record.get("meanings", [])
    )

    if isinstance(stored_meanings, list):

        for item in stored_meanings:

            if not isinstance(item, dict):
                continue

            definition = clean_text(
                item.get(
                    "definition",
                    item.get("meaning", "")
                )
            )

            if definition:

                meanings.append({
                    "part_of_speech": clean_text(
                        item.get("part_of_speech", "")
                    ),
                    "definition": definition,
                    "source": clean_text(
                        item.get("source", "Reference data")
                    )
                })

    if meanings:
        return meanings

    try:

        manual_meanings = search_manual_meanings(word)

        for item in manual_meanings:

            definition = clean_text(
                item.get("meaning", "")
            )

            if definition:

                meanings.append({
                    "part_of_speech": clean_text(
                        item.get("part_of_speech", "")
                    ),
                    "definition": definition,
                    "source": clean_text(
                        item.get(
                            "source",
                            "Project reference data"
                        )
                    )
                })

    except Exception:
        pass

    return meanings


# =========================================================
# ETYMOLOGY AND ORIGIN
# =========================================================

def get_etymology_text(record, ai_data):

    value = ai_data.get("etymology", "")

    if isinstance(value, list):

        return "\n\n".join(
            clean_text(item)
            for item in value
            if clean_text(item)
        )

    if clean_text(value):
        return clean_text(value)

    sections = record.get(
        "wiktionary_sections",
        record.get("etymologies", [])
    )

    if isinstance(sections, list):

        return "\n\n".join(
            clean_text(item)
            for item in sections
            if clean_text(item)
        )

    return clean_text(sections)


def get_origin_text(ai_data):

    return clean_text(
        ai_data.get("origin", "")
    )


def get_uncertainty_text(ai_data):

    return clean_text(
        ai_data.get("uncertainty", "")
    )


def get_evidence_note(ai_data):

    return clean_text(
        ai_data.get("evidence_note", "")
    )


# =========================================================
# HISTORICAL FORMS
# =========================================================

def get_historical_forms(graph, word):

    forms = []
    seen = set()

    for node, data in graph.nodes(data=True):

        if data.get("category") != "historical":
            continue

        label = clean_text(
            data.get("label", str(node))
        )

        language = clean_text(
            data.get("language", "")
        )

        key = (label.lower(), language.lower())

        if key in seen:
            continue

        seen.add(key)

        forms.append({
            "label": label,
            "language": language
        })

    try:

        manual_forms = search_manual_history(word)

        for item in manual_forms:

            label = clean_text(
                item.get("historical_form", "")
            )

            language = clean_text(
                item.get("language", "")
            )

            if not label:
                continue

            key = (label.lower(), language.lower())

            if key not in seen:

                seen.add(key)

                forms.append({
                    "label": label,
                    "language": language
                })

    except Exception:
        pass

    return forms


# =========================================================
# ADDITIONAL LEXICAL RELATIONS
# =========================================================

def get_additional_relations(word):

    try:
        return search_additional_relations(word)

    except Exception:
        return []


# =========================================================
# INTERFACE DESIGN
# =========================================================

st.markdown("""
<style>

:root {
    --ivory: #F5F1E8;
    --paper: #FFFEFA;
    --blue: #29465B;
    --text: #334155;
    --muted: #7B8490;
    --border: #E8E1D5;
}

.stApp {
    background:
        radial-gradient(
            circle at 10% 5%,
            rgba(255, 255, 255, 0.75),
            transparent 35%
        ),
        radial-gradient(
            circle at 90% 90%,
            rgba(225, 215, 195, 0.20),
            transparent 35%
        ),
        #F5F1E8;

    color: #334155;
}

.block-container {
    padding-top: 2.5rem;
    padding-bottom: 3rem;
    max-width: 1500px;
}

.main-title {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 38px;
    font-weight: 700;
    letter-spacing: -0.8px;
    color: #29465B;
    margin-bottom: 2px;
}

.subtitle {
    color: #7B8490;
    font-size: 15px;
    margin-top: 4px;
    margin-bottom: 30px;
    letter-spacing: 0.2px;
}

.section-title {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 21px;
    font-weight: 600;
    color: #29465B;
    margin-top: 12px;
    margin-bottom: 14px;
}

.word-title {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 32px;
    font-weight: 700;
    color: #29465B;
    margin-bottom: 8px;
}

.meaning-text {
    font-size: 14px;
    line-height: 1.7;
    color: #334155;
    margin-top: 5px;
}

.source-text {
    font-size: 12px;
    line-height: 1.8;
    color: #7B8490;
}

.source-text a {
    color: #64869F;
    text-decoration: none;
}

.source-text a:hover {
    color: #29465B;
    text-decoration: underline;
}

div[data-testid="stTextInput"] input {
    background-color: #FFFEFA;
    border: 1px solid #DED6C9;
    border-radius: 12px;
    min-height: 44px;
    color: #334155;
    font-size: 15px;
}

div[data-testid="stTextInput"] input:focus {
    border-color: #7892AA;
    box-shadow: 0 0 0 2px rgba(41, 70, 91, 0.10);
}

div[data-testid="stButton"] button {
    border-radius: 12px;
    background-color: #C58F7B !important;
    color: white !important;
    border: 1px solid #C58F7B !important;
    min-height: 44px;
    font-weight: 500;
}

div[data-testid="stButton"] button:hover {
    background-color: #A96F5C !important;
    border-color: #A96F5C !important;
    color: white !important;
}

hr {
    border-color: #E8E1D5;
}

div[data-testid="stCaptionContainer"] {
    color: #87909B;
    font-size: 12px;
}

a {
    color: #64869F;
}

header[data-testid="stHeader"] {
    background: transparent;
}

/* LEGEND */

.legend-container {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-top: 12px;
    margin-bottom: 12px;
}

.legend-container span {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 7px;
    font-size: 13px;
    color: #475569;
}

.legend-target {
    background-color: rgba(197, 143, 123, 0.25);
}

.legend-historical {
    background-color: rgba(184, 164, 204, 0.30);
}

.legend-family {
    background-color: rgba(169, 195, 177, 0.35);
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# APPLICATION TITLE
# =========================================================

st.markdown(
    '<div class="main-title">Educational Etymology</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Explore the history and structure of English vocabulary.'
    '</div>',
    unsafe_allow_html=True
)


# =========================================================
# LOAD DEMO DATA
# =========================================================

demo_data = load_demo_data()

if not demo_data:

    st.error(
        "The demonstration data file could not be loaded. "
        "Please check data/demo_ai_data.json."
    )


# =========================================================
# SEARCH BAR
# =========================================================

search_col, button_col = st.columns([4, 1])

with search_col:

    word = st.text_input(
        "Enter an English word",
        placeholder="For example, cat"
    )

with button_col:

    st.write("")
    search_button = st.button("Explore word")


st.caption(
    "Available demonstration words: "
    "cat · school · woman · make · road"
)


# =========================================================
# SEARCH AND DISPLAY RESULTS
# =========================================================

if search_button:

    if not word.strip():

        st.warning("Please enter an English word.")

    elif not re.fullmatch(
            r"[A-Za-z][A-Za-z'-]*",
            word.strip()
    ):

        st.warning(
            "Please enter a valid English word using letters."
        )

    else:

        word = word.strip().lower()

        if word not in DEMO_WORDS:

            st.warning(
                "This is a demonstration version. "
                "Please choose one of the five available words: "
                "cat, school, woman, make or road."
            )

        else:

            record = get_word_record(
                demo_data,
                word
            )

            if not record:

                st.error(
                    "No demonstration data was found for this word. "
                    "Please check demo_ai_data.json."
                )

            else:

                ai_data = get_ai_record(record)

                with st.spinner("Exploring the word..."):

                    graph = build_graph(word)

                    meanings = get_meanings(
                        record,
                        ai_data,
                        word
                    )

                    etymology_text = get_etymology_text(
                        record,
                        ai_data
                    )

                    origin_text = get_origin_text(
                        ai_data
                    )

                    uncertainty_text = get_uncertainty_text(
                        ai_data
                    )

                    evidence_note = get_evidence_note(
                        ai_data
                    )

                    historical_forms = get_historical_forms(
                        graph,
                        word
                    )

                    additional_relations = get_additional_relations(
                        word
                    )

                if graph.number_of_nodes() == 0:

                    st.error(
                        "No etymological graph data was found "
                        "for this word."
                    )

                else:

                    graph_col, info_col = st.columns(
                        [2.2, 1]
                    )

                    # =================================================
                    # LEFT COLUMN — GRAPH
                    # =================================================

                    with graph_col:

                        st.markdown(
                            '<div class="section-title">'
                            'Etymological Graph'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        html_path = create_visualization(
                            graph
                        )

                        with open(
                                html_path,
                                "r",
                                encoding="utf-8"
                        ) as file:

                            graph_html = file.read()

                        components.html(
                            graph_html,
                            height=700,
                            scrolling=True
                        )

                        st.markdown("---")

                        st.markdown("### Legend")

                        st.markdown(
                            '<span class="legend-target">'
                            'Target word</span> '
                            '<span class="legend-historical">'
                            'Historical forms</span> '
                            '<span class="legend-family">'
                            'Word family</span>',
                            unsafe_allow_html=True
                        )

                        st.markdown("---")

                        # ---------------------------------------------
                        # ADDITIONAL LEXICAL RELATIONS
                        # ---------------------------------------------

                        st.markdown(
                            '<div class="section-title">'
                            'Additional Lexical Relations'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        relation_names = {
                            "cognate_of": "Cognates",
                            "etymologically_related_to":
                                "Etymologically Related Words",
                            "has_root": "Shared Historical Roots",
                            "abbreviation_of": "Abbreviations"
                        }

                        if additional_relations:

                            grouped_relations = {}

                            for (
                                    relation_type,
                                    term,
                                    language
                            ) in additional_relations:

                                title = relation_names.get(
                                    relation_type,
                                    relation_type.replace(
                                        "_", " "
                                    ).title()
                                )

                                grouped_relations.setdefault(
                                    title,
                                    []
                                ).append((term, language))

                            for title, items in grouped_relations.items():

                                st.markdown(
                                    f"**{html.escape(str(title))}**"
                                )

                                for term, language in items:

                                    safe_term = html.escape(
                                        str(term)
                                    )

                                    safe_language = html.escape(
                                        str(language)
                                    )

                                    if safe_language:

                                        st.write(
                                            safe_term
                                            + " ("
                                            + safe_language
                                            + ")"
                                        )

                                    else:

                                        st.write(safe_term)

                        else:

                            st.write(
                                "No additional lexical relations "
                                "found in the available database."
                            )


                    # =================================================
                    # RIGHT COLUMN — INFORMATION PANEL
                    # =================================================

                    with info_col:

                        safe_word = html.escape(
                            word.capitalize()
                        )

                        st.markdown(
                            '<div class="word-title">'
                            + safe_word
                            + '</div>',
                            unsafe_allow_html=True
                        )

                        st.markdown("---")

                        # ---------------------------------------------
                        # MEANING
                        # ---------------------------------------------

                        st.markdown(
                            '<div class="section-title">'
                            'Meaning'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        if meanings:

                            for meaning in meanings[:5]:

                                part_of_speech = html.escape(
                                    meaning.get(
                                        "part_of_speech",
                                        ""
                                    )
                                )

                                definition = html.escape(
                                    meaning.get(
                                        "definition",
                                        ""
                                    )
                                )

                                if part_of_speech:

                                    st.markdown(
                                        f"*{part_of_speech}*"
                                    )

                                st.markdown(
                                    '<div class="meaning-text">'
                                    + definition
                                    + '</div>',
                                    unsafe_allow_html=True
                                )

                                st.caption(
                                    "Source: "
                                    + meaning.get(
                                        "source",
                                        "Reference data"
                                    )
                                )

                        else:

                            st.write(
                                "Meaning could not be established "
                                "from the available sources."
                            )


                        # ---------------------------------------------
                        # ETYMOLOGY
                        # ---------------------------------------------

                        st.markdown("---")

                        st.markdown(
                            '<div class="section-title">'
                            'Etymology'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        if etymology_text:

                            st.write(etymology_text)

                        else:

                            st.write(
                                "Etymological information could not "
                                "be established from the available sources."
                            )


                        # ---------------------------------------------
                        # ORIGIN
                        # ---------------------------------------------

                        st.markdown("---")

                        st.markdown(
                            '<div class="section-title">'
                            'Origin'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        if origin_text:

                            st.write(origin_text)

                        else:

                            st.write(
                                "Origin information could not be "
                                "established from the available evidence."
                            )


                        # ---------------------------------------------
                        # UNCERTAINTY
                        # ---------------------------------------------

                        if uncertainty_text:

                            st.markdown("---")

                            st.markdown(
                                '<div class="section-title">'
                                'Uncertainty'
                                '</div>',
                                unsafe_allow_html=True
                            )

                            st.write(uncertainty_text)


                        # ---------------------------------------------
                        # HISTORICAL FORMS
                        # ---------------------------------------------

                        st.markdown("---")

                        st.markdown(
                            '<div class="section-title">'
                            'Historical Forms'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        if historical_forms:

                            for form in historical_forms:

                                safe_label = html.escape(
                                    form["label"]
                                )

                                safe_language = html.escape(
                                    form["language"]
                                )

                                st.markdown(
                                    f"**{safe_label}**"
                                )

                                if safe_language:

                                    st.caption(
                                        safe_language
                                    )

                        else:

                            st.write(
                                "No historical forms found."
                            )


                        # ---------------------------------------------
                        # EVIDENCE
                        # ---------------------------------------------

                        if evidence_note:

                            st.markdown("---")

                            st.markdown(
                                '<div class="section-title">'
                                'Evidence'
                                '</div>',
                                unsafe_allow_html=True
                            )

                            st.write(evidence_note)


                        # ---------------------------------------------
                        # SOURCES
                        # ---------------------------------------------

                        st.markdown("---")

                        st.markdown(
                            '<div class="section-title">'
                            'Sources'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        st.markdown(
                            '<div class="source-text">'
                            'Etymology: '
                            '<a href="https://en.wiktionary.org/" '
                            'target="_blank">Wiktionary</a>'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        st.markdown(
                            '<div class="source-text">'
                            'Etymological graph: '
                            '<a href="https://github.com/droher/etymology-db" '
                            'target="_blank">Etymology Database</a>'
                            '</div>',
                            unsafe_allow_html=True
                        )

                        st.markdown(
                            '<div class="source-text">'
                            'Definitions: project reference data '
                            'and Oxford Learner\'s Dictionaries'
                            '</div>',
                            unsafe_allow_html=True
                        )
