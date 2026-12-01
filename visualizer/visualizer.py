
from pathlib import Path
from pyvis.network import Network


# Цвета категорий узлов
CATEGORY_COLORS = {
    "target": "#C58F7B",
    "historical": "#B8A4CC",
    "word_family": "#A9C3B1",
    "cognate": "#A9C4D5",
    "related": "#D9C3A5",
}


# Названия связей
RELATION_NAMES = {
    "inherited_from": "Historical development",
    "historical_form": "Historical form",
    "developed_from": "Earlier etymon",
    "derived_from": "Derived from",
    "borrowed_from": "Borrowed from",
    "doublet_with": "Doublet with",
    "derivation": "Derivation",
    "compounding": "Compounding",
}


# Цвета стрелок
RELATION_COLORS = {
    "inherited_from": "#927BAA",
    "historical_form": "#927BAA",
    "developed_from": "#7D91A5",
    "derived_from": "#64869F",
    "borrowed_from": "#C17C68",
    "doublet_with": "#A18F78",
    "derivation": "#658873",
    "compounding": "#658873",
}


# Типы линий
RELATION_DASHES = {
    "inherited_from": False,
    "historical_form": False,
    "developed_from": False,
    "derived_from": False,
    "borrowed_from": False,
    "doublet_with": True,
    "derivation": False,
    "compounding": False,
}


def create_visualization(graph):

    net = Network(
        height="750px",
        width="100%",
        directed=True,
        bgcolor="#FFFEFA",
        font_color="#334155"
    )

    # Настройки графа
    net.set_options("""
    {
        "layout": {
            "hierarchical": {
                "enabled": true,
                "direction": "UD",
                "sortMethod": "directed",
                "levelSeparation": 230,
                "nodeSpacing": 240,
                "treeSpacing": 280
            }
        },
        "physics": {
            "enabled": false
        },
        "nodes": {
            "shape": "box",
            "margin": 12,
            "borderWidth": 1,
            "borderWidthSelected": 2,
            "font": {
                "face": "Georgia",
                "size": 16,
                "color": "#334155",
                "multi": true
            },
            "shadow": {
                "enabled": true,
                "color": "rgba(45, 55, 72, 0.12)",
                "size": 8,
                "x": 2,
                "y": 3
            }
        },
        "edges": {
            "smooth": {
                "enabled": true,
                "type": "cubicBezier",
                "roundness": 0.35
            },
            "arrows": {
                "to": {
                    "enabled": true,
                    "scaleFactor": 0.8
                }
            },
            "font": {
                "face": "Arial",
                "size": 11,
                "color": "#526477",
                "strokeWidth": 3,
                "strokeColor": "#FFFEFA",
                "align": "middle"
            },
            "width": 1.8,
            "selectionWidth": 2.5
        },
        "interaction": {
            "hover": true,
            "navigationButtons": true,
            "keyboard": true
        }
    }
    """)

    # ======================================
    # ДОБАВЛЕНИЕ УЗЛОВ
    # ======================================

    for node, data in graph.nodes(data=True):

        category = data.get("category", "historical")

        node_color = CATEGORY_COLORS.get(
            category,
            "#D9C3A5"
        )

        label = data.get("label", str(node))

        language = data.get("language", "")
        source = data.get("source", "")
        notes = data.get("notes", "")

        title_parts = [
            f"Category: {category}",
            f"Language: {language}" if language else "",
            f"Source: {source}" if source else "",
            f"Notes: {notes}" if notes else ""
        ]

        title = "\n".join(
            part for part in title_parts if part
        )

        net.add_node(
            str(node),
            label=label,
            title=title,
            color={
                "background": node_color,
                "border": "#FFFFFF",
                "highlight": {
                    "background": node_color,
                    "border": "#29465B"
                },
                "hover": {
                    "background": node_color,
                    "border": "#29465B"
                }
            },
            shape="box"
        )

    # ======================================
    # ДОБАВЛЕНИЕ СТРЕЛОК
    # ======================================

    for source, target, data in graph.edges(data=True):

        relation = data.get("relation", "related")

        relation_label = RELATION_NAMES.get(
            relation,
            relation.replace("_", " ").capitalize()
        )

        edge_color = RELATION_COLORS.get(
            relation,
            "#A18F78"
        )

        dashed = RELATION_DASHES.get(
            relation,
            False
        )

        source_info = data.get("source", "")
        notes = data.get("notes", "")

        title_parts = [
            f"Relation: {relation_label}",
            f"Source: {source_info}" if source_info else "",
            f"Notes: {notes}" if notes else ""
        ]

        edge_title = "\n".join(
            part for part in title_parts if part
        )

        net.add_edge(
            str(source),
            str(target),
            label=relation_label,
            title=edge_title,
            color={
                "color": edge_color,
                "highlight": edge_color,
                "hover": edge_color
            },
            width=1.8,
            dashes=dashed,
            arrows="to",
            font={
                "size": 11,
                "color": "#526477",
                "strokeWidth": 3,
                "strokeColor": "#FFFEFA",
                "align": "middle"
            }
        )

    # ======================================
    # СОХРАНЕНИЕ ГРАФА
    # ======================================

    output_dir = Path(__file__).resolve().parent

    output_path = output_dir / "etymology_graph.html"

    net.write_html(
        str(output_path),
        notebook=False,
        open_browser=False
    )

    return output_path

