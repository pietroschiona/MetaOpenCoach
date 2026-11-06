"""Autoprove del verificatore: ogni mutazione che deve produrre rosso è riprodotta qui.

Se il verificatore smette di vedere una di queste sei mutazioni (P1-P6), questo file
fallisce prima che il buco arrivi in produzione.
"""

from __future__ import annotations

from pathlib import Path

from ui_extract import (
    collect_ids,
    collect_nodes,
    duplicate_ids,
    duplicate_row_ids,
    inventory_citations,
    rows_without_node,
    uncovered_nodes,
)

PAGE = """<!DOCTYPE html>
<html><head><title>Roster</title></head><body>
<nav><a href="/">Panoramica</a></nav>
<h1>Roster</h1>
<input id="search" type="search">
<label for="search">Cerca</label>
</body></html>
"""

INVENTORY = """# Inventario

| ID | Elemento | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W01 | Ricerca `<input>` | `index.html:2-6` | Trovare | tieni | N3 |
"""


def make_tree(tmp_path: Path, page: str = PAGE, inventory: str = INVENTORY) -> Path:
    public = tmp_path / "template_core" / "metaopencoach_base" / "public"
    public.mkdir(parents=True, exist_ok=True)
    (public / "index.html").write_text(page, encoding="utf-8")
    (tmp_path / "src_python").mkdir(exist_ok=True)
    (tmp_path / "src_python" / "app_builder_ui.py").write_text("", encoding="utf-8")
    docs = tmp_path / "docs" / "ui-redesign"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "00-inventario-elementi.md").write_text(inventory, encoding="utf-8")
    return tmp_path


def test_p1_added_node_leaves_uncovered(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    assert len(uncovered_nodes(collect_nodes(root), inventory_citations(root))) == 0
    changed = PAGE.replace("</body>", '<button id="nuovo">Nuovo</button>\n</body>')
    root = make_tree(tmp_path, page=changed)
    assert any(node.tag == "button" for node in uncovered_nodes(collect_nodes(root), inventory_citations(root)))


def test_p2_removed_row_leaves_node_uncovered(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    changed = INVENTORY.replace("| W01 | Ricerca `<input>` | `index.html:2-6` | Trovare | tieni | N3 |\n", "")

    root = make_tree(tmp_path, inventory=changed)
    assert uncovered_nodes(collect_nodes(root), inventory_citations(root))


def test_p3_duplicate_ids_are_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    changed = INVENTORY + "| W01 | Doppione `<input>` | `index.html:5` | Trovare | tieni | N3 |\n"
    root = make_tree(tmp_path, inventory=changed)
    assert duplicate_row_ids(root)
    duplicated_page = PAGE.replace('<h1>Roster</h1>', '<h1 id="search">Roster</h1>')
    root = make_tree(tmp_path, page=duplicated_page)
    assert duplicate_ids(collect_ids(root))


def test_p4_input_on_two_lines_is_seen(tmp_path: Path) -> None:
    changed = PAGE.replace(
        '<input id="search" type="search">',
        '<input\n  id="search"\n  type="search">',
    )
    root = make_tree(tmp_path, page=changed)
    nodes = collect_nodes(root)
    assert any(node.tag == "input" and node.node_id == "search" for node in nodes)


def test_p5_new_nav_link_is_extracted(tmp_path: Path) -> None:
    changed = PAGE.replace(
        '<nav><a href="/">Panoramica</a></nav>',
        '<nav><a href="/">Panoramica</a><a href="/nuovo">Nuovo</a></nav>',
    )
    root = make_tree(tmp_path, page=changed)
    assert any(node.tag == "a" for node in collect_nodes(root))


def test_p6_wrong_anchor_does_not_resolve(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    assert not rows_without_node(root)
    changed = INVENTORY.replace("`index.html:2-6`", "`index.html:99`")
    root = make_tree(tmp_path, inventory=changed)
    assert rows_without_node(root)
