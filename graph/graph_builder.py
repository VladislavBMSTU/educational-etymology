
import re
import networkx as nx

from database.db_manager import search_word, search_by_term_id
from database.word_family_manager import search_word_family
from database.manual_data_manager import search_manual_history


LANGUAGE_ORDER = {
    "English": 0,
    "Middle English": 1,
    "Early Modern English": 1,
    "Old English": 2,
    "Anglo-Norman": 2,
    "Old French": 3,
    "Middle Dutch": 3,
    "Old Dutch": 3,
    "Late Latin": 3,
    "Latin": 4,
    "Ancient Greek": 4,
    "Proto-West Germanic": 5,
    "Proto-Germanic": 6,
    "Proto-Hellenic": 5,
    "Proto-Indo-European": 7,
}


ADDITIONAL_RELATIONS = {
    "derived_from",
    "borrowed_from",
    "doublet_with",
}


# Для этих слов используем проверенные ручные цепочки
# вместо автоматических исторических связей из базы.
MANUAL_HISTORY_WORDS = {
    "family",
    "make",
    "people",
    "money",
}


# Эти слова продолжают использовать прежнюю логику базы.
EXISTING_VERIFIED_WORDS = {
    "cat",
    "school",
    "woman",
}


def clean_term(term):
    """Удаляет техническую разметку из названия слова."""

    if not term:
        return ""

    term = term.strip()
    term = re.sub(r"^\[id\d+\|", "", term)
    term = term.replace("]", "")
    term = term.lstrip("@")

    return term.strip()


def language_order(language):
    """Возвращает порядок исторической языковой стадии."""

    return LANGUAGE_ORDER.get(language, 100)


def add_node(
        graph,
        term_id,
        term,
        language,
        category="historical"
):
    """Добавляет узел в граф."""

    if not term_id or not term:
        return

    graph.add_node(
        term_id,
        label=f"{clean_term(term)}\n({language})",
        language=language,
        category=category
    )


def add_relation_edge(graph, source_id, row):
    """Добавляет связь из базы данных."""

    related_id = row[4]
    related_term = row[6]
    related_lang = row[5]
    relation = row[3]

    if not related_id or not related_term:
        return

    if related_id == source_id:
        return

    add_node(
        graph,
        related_id,
        related_term,
        related_lang
    )

    graph.add_edge(
        source_id,
        related_id,
        relation=relation
    )


def build_manual_historical_chain(
        graph,
        target_id,
        word
):
    """
    Строит историческую цепочку из manual_history.csv.

    Порядок записей в CSV определяет порядок цепочки:
    современное слово -> исторические формы.
    """

    rows = search_manual_history(word)

    if not rows:
        return

    previous_id = target_id

    for index, row in enumerate(rows):

        historical_form = clean_term(
            row.get("historical_form", "")
        )

        language = row.get("language", "").strip()
        relation = row.get("relation", "").strip()

        source = row.get("source", "").strip()
        notes = row.get("notes", "").strip()

        if not historical_form or not language:
            continue

        # Создаём отдельный ID для ручного узла.
        manual_id = (
            f"manual:{word}:{index}:"
            f"{language}:{historical_form}"
        )

        add_node(
            graph,
            manual_id,
            historical_form,
            language,
            category="historical"
        )

        # Сохраняем информацию об источнике и примечаниях.
        graph.nodes[manual_id]["source"] = source
        graph.nodes[manual_id]["notes"] = notes

        graph.add_edge(
            previous_id,
            manual_id,
            relation=relation,
            source=source,
            notes=notes
        )

        previous_id = manual_id


def build_historical_chain(graph, target_id, rows):
    """
    Строит основную цепочку наследования
    из верхнеуровневой группы group_derived_root.
    """

    derived_groups = [
        row for row in rows
        if (
                row[3] == "group_derived_root"
                and row[8]
                and not row[9]
        )
    ]

    candidates = []

    for group in derived_groups:

        group_id = group[8]

        children = [
            row for row in rows
            if (
                    row[9] == group_id
                    and row[3] == "inherited_from"
                    and row[4]
                    and row[6]
            )
        ]

        if children:
            candidates.append((len(children), children))

    if not candidates:
        return

    candidates.sort(
        key=lambda item: item[0],
        reverse=True
    )

    historical_rows = candidates[0][1]

    historical_rows.sort(
        key=lambda row: (
            language_order(row[5]),
            row[10] if row[10] is not None else 999999
        )
    )

    previous_id = target_id

    for row in historical_rows:

        related_id = row[4]

        add_node(
            graph,
            related_id,
            row[6],
            row[5]
        )

        graph.add_edge(
            previous_id,
            related_id,
            relation="inherited_from"
        )

        previous_id = related_id


def add_standalone_historical_relations(
        graph,
        target_id,
        rows
):
    """
    Добавляет отдельные исторические связи inherited_from,
    которые не вошли в основную групповую цепочку.
    """

    for row in rows:

        if row[3] != "inherited_from":
            continue

        related_id = row[4]
        related_term = row[6]
        related_lang = row[5]

        if not related_id or not related_term:
            continue

        if related_id == target_id:
            continue

        if graph.has_edge(target_id, related_id):
            continue

        add_node(
            graph,
            related_id,
            related_term,
            related_lang
        )

        graph.add_edge(
            target_id,
            related_id,
            relation="inherited_from"
        )


def connect_woman_historical_chain(
        graph,
        target_id,
        rows
):
    """
    Соединяет подтвержденную историческую цепочку woman:

    Modern English -> Middle English -> Old English.
    """

    middle_id = None
    old_id = None

    for row in rows:

        if row[3] != "inherited_from":
            continue

        if row[5] == "Middle English":
            middle_id = row[4]

        elif row[5] == "Old English":
            old_id = row[4]

    if not middle_id or not old_id:
        return

    if middle_id not in graph or old_id not in graph:
        return

    # Удаляем прямую связь Modern English -> Old English.
    if graph.has_edge(target_id, old_id):
        graph.remove_edge(target_id, old_id)

    # Добавляем связь Middle English -> Old English.
    graph.add_edge(
        middle_id,
        old_id,
        relation="inherited_from"
    )


def build_additional_relations(
        graph,
        target_id,
        max_depth=2
):
    """
    Добавляет дополнительные этимологические связи.

    Обрабатывает:
        derived_from
        borrowed_from
        doublet_with

    Не включает их в основную цепочку наследования.
    """

    source_nodes = [
        node
        for node, data in graph.nodes(data=True)
        if data.get("category") in ("target", "historical")
    ]

    if target_id not in source_nodes:
        source_nodes.insert(0, target_id)

    visited = set()

    for current_id in source_nodes:

        if current_id in visited:
            continue

        visited.add(current_id)

        rows = search_by_term_id(current_id)

        for row in rows:

            relation = row[3]

            if relation not in ADDITIONAL_RELATIONS:
                continue

            if not row[4] or not row[6]:
                continue

            add_relation_edge(
                graph,
                current_id,
                row
            )


def build_word_family(graph, target_id, word):
    """Добавляет современные производные и сложные слова."""

    family = search_word_family(word)

    unique_family = {}

    for item in family:

        related_word = item["related_word"].strip()

        if related_word:
            unique_family[related_word.lower()] = item

    for item in unique_family.values():

        related_word = item["related_word"].strip()
        relation = item["relation"].strip()

        graph.add_node(
            related_word,
            label=related_word,
            language="English",
            category="word_family",
            formation=relation,
            note=item.get("note", "")
        )

        graph.add_edge(
            target_id,
            related_word,
            relation=relation
        )


def build_graph(word, max_depth=2):
    """
    Строит этимологический граф английского слова.

    Для family, make, people и money:
        использует ручные исторические цепочки.

    Для остальных слов:
        использует данные основной базы.

    Современное словообразование:
        derivation
        compounding
    """

    graph = nx.DiGraph()

    word = word.strip().lower()

    if not word:
        return graph

    initial_rows = search_word(word)

    if not initial_rows:
        return graph

    target_id = initial_rows[0][0]
    target_term = clean_term(initial_rows[0][2])

    graph.add_node(
        target_id,
        label=target_term,
        language="English",
        category="target"
    )

    # 1. Исторические данные.
    if word in MANUAL_HISTORY_WORDS:

        build_manual_historical_chain(
            graph,
            target_id,
            word
        )

    else:

        # Основная историческая цепочка из базы.
        build_historical_chain(
            graph,
            target_id,
            initial_rows
        )

        # Отдельные исторические связи.
        add_standalone_historical_relations(
            graph,
            target_id,
            initial_rows
        )

        # Специально проверенная цепочка woman.
        if word == "woman":
            connect_woman_historical_chain(
                graph,
                target_id,
                initial_rows
            )

    # 2. Дополнительные этимологические связи.
    # Для слов с ручной историей пока не добавляем
    # автоматические связи из базы, чтобы не смешивать
    # проверенную цепочку с неподтверждёнными данными.
    if word not in MANUAL_HISTORY_WORDS:

        build_additional_relations(
            graph,
            target_id,
            max_depth=max_depth
        )

    # 3. Современная словообразовательная семья.
    build_word_family(
        graph,
        target_id,
        word
    )

    return graph

