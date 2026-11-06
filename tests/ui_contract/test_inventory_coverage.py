"""Contratto di copertura fra il codice UI esistente e `00-inventario-elementi.md`.

Quattro domande, quattro test:

1. ogni nodo estraibile dal codice cade dentro una citazione `file:riga` dell'inventario;
2. ogni riga con un'àncora UI risolve a un nodo reale;
3. la tabella dei conteggi e l'intestazione sommano quanto le righe;
4. ogni file citato dai documenti esiste davvero.

Nessuna dipendenza oltre pytest: il parsing usa `html.parser` e `ast` della stdlib.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from ui_extract import (
    collect_ids,
    collect_nodes,
    duplicate_ids,
    duplicate_row_ids,
    inventory_citations,
    inventory_rows,
    rows_without_node,
    uncovered_nodes,
)

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "docs" / "ui-redesign" / "00-inventario-elementi.md"
DOCS = ROOT / "docs" / "ui-redesign"
LEGACY_PUBLIC = Path(__file__).resolve().parent / "legacy" / "template_core" / "metaopencoach_base" / "public"
NODES = collect_nodes(ROOT, LEGACY_PUBLIC)


def rows() -> list[tuple[str, str]]:
    return [(element_id, placement) for element_id, placement, _line in inventory_rows(ROOT)]


def test_every_ui_node_is_inventoried() -> None:
    uncovered = uncovered_nodes(NODES, inventory_citations(ROOT))
    labelled = [
        f"{node.file}:{node.line} {node.tag}{('#' + node.node_id) if node.node_id else ''}"
        for node in uncovered
    ]
    assert not labelled, "nodi UI senza riga nell'inventario:\n" + "\n".join(labelled)


def test_every_inventory_anchor_exists() -> None:
    orphan_rows = rows_without_node(ROOT, NODES)
    assert not orphan_rows, "righe dell'inventario senza nodo reale:\n" + "\n".join(
        f"riga {line}: {element_id}" for element_id, line in orphan_rows
    )


def test_every_inventory_row_survives() -> None:
    """Se una riga sparisce, il suo nodo resta scoperto: il test 1 diventa rosso."""
    assert len(rows()) == len(set(element_id for element_id, _ in rows()))
    assert not duplicate_row_ids(ROOT), "ID duplicati nell'inventario: " + ", ".join(
        duplicate_row_ids(ROOT)
    )


def test_ids_are_unique() -> None:
    assert not duplicate_row_ids(ROOT), "ID duplicati nell'inventario: " + ", ".join(
        duplicate_row_ids(ROOT)
    )
    assert not duplicate_ids(collect_ids(ROOT)), "id HTML duplicati: " + ", ".join(
        duplicate_ids(collect_ids(ROOT))
    )


def test_counts_table_matches_rows() -> None:
    counted = Counter()
    for element_id, placement in rows():
        match = re.search(r"\bN(\d+)\b", placement)
        assert match, f"{element_id}: collocazione assente o illeggibile ({placement!r})"
        counted[f"N{match.group(1)}"] += 1

    text = INVENTORY.read_text(encoding="utf-8")
    table = {
        f"N{key}": int(value)
        for key, value in re.findall(r"\|\s*N(\d+)[^|]*\|\s*(\d+)\s*\|", text)
    }
    assert table, "tabella dei conteggi non trovata"

    declared = re.search(
        r"\*\*(\d+) elementi\*\*\s*\((\d+) web \+ (\d+) compilatore\)", text
    )
    assert declared, "intestazione con il totale non trovata"

    all_rows = rows()
    web = sum(1 for element_id, _ in all_rows if element_id.startswith("W"))
    compiler = sum(1 for element_id, _ in all_rows if element_id.startswith("C"))

    assert table == dict(counted), (
        f"tabella {dict(sorted(table.items()))} diversa dalle righe "
        f"{dict(sorted(counted.items()))}"
    )
    assert int(declared.group(1)) == len(all_rows), (
        f"intestazione dichiara {declared.group(1)} elementi, le righe sono {len(all_rows)}"
    )
    assert (int(declared.group(2)), int(declared.group(3))) == (web, compiler), (
        f"intestazione dichiara {declared.group(2)} web + {declared.group(3)} compilatore, "
        f"le righe sono {web} + {compiler}"
    )


def _repo_paths() -> set[str]:
    skip = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}
    paths: set[str] = set()
    for path in ROOT.rglob("*"):
        if path.is_file() and not (skip & set(path.parts)):
            paths.add(path.relative_to(ROOT).as_posix())
    return paths


def test_cited_files_exist() -> None:
    """Le prove devono esistere: citazioni con `:riga` e ogni file nominato nell'inventario.

    I file che il piano deve ancora creare (`chrome.css`, `panoramica.html`) sono obiettivi, non
    prove: restano fuori dal controllo finché non vengono citati con un ancoraggio di riga.
    """
    known = _repo_paths()
    token = re.compile(
        r"`([\w./-]+\.(?:md|py|js|css|json|html|txt|png|svg|fig))(:\d+)?`"
    )
    missing = []
    for doc in sorted(DOCS.glob("*.md")):
        for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            for candidate, anchor in token.findall(line):
                if doc.name != INVENTORY.name and not anchor:
                    continue
                if any(path == candidate or path.endswith("/" + candidate) for path in known):
                    continue
                missing.append(f"{doc.name}:{number} {candidate}")
    assert not missing, "file citati e inesistenti:\n" + "\n".join(missing)
