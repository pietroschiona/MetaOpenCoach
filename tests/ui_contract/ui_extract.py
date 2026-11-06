"""Estrae i nodi UI dal codice reale e legge le citazioni dell'inventario.

Il modulo non conosce pytest: tutte le funzioni accettano una radice, così le fixture
sintetiche di `test_checker_self.py` possono esercitare lo stesso verificatore.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

PAGES = ["index.html", "dashboard.html", "clients.html", "settings.html"]
CONTROL_TAGS = {"button", "input", "select", "textarea", "canvas"}
HEADING_TAGS = {"h2", "h3", "h4"}
CTK_CLASSES = {
    "CTkButton",
    "CTkEntry",
    "CTkTextbox",
    "CTkComboBox",
    "CTkOptionMenu",
    "CTkSwitch",
    "CTkSegmentedButton",
    "CTkSlider",
    "CTkCheckBox",
}
CITE = re.compile(r"([\w./-]+\.(?:html|js|css|py)):(\d+)(?:-(\d+))?")
BARE = re.compile(r"(\d+)(?:-(\d+))?")
ROW = re.compile(r"^\|\s*([WC]\d{2,3})\s*\|")
TOKEN = re.compile(r"`([^`]+)`")


@dataclass(frozen=True)
class Node:
    file: str
    line: int
    tag: str
    node_id: str = ""


class _Parser(HTMLParser):
    """Raccoglie nodi e id, saltando `<script>` e `<style>`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.nodes: list[tuple[int, str, str]] = []
        self.ids: list[tuple[int, str]] = []
        self._skip = 0
        self._nav_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
            return
        if self._skip:
            return
        attr = dict(attrs)
        line = self.getpos()[0]
        node_id = attr.get("id") or ""
        if node_id:
            self.ids.append((line, node_id))
        if tag in CONTROL_TAGS:
            self.nodes.append((line, tag, node_id))
        elif tag in HEADING_TAGS and "section-title" in (attr.get("class") or ""):
            self.nodes.append((line, tag, node_id))
        elif tag == "span" and node_id.startswith("metric-"):
            self.nodes.append((line, tag, node_id))
        elif tag == "ul" and node_id.startswith("insights-"):
            self.nodes.append((line, tag, node_id))
        elif tag == "nav":
            self._nav_depth += 1
        elif tag == "a" and self._nav_depth and attr.get("href") is not None:
            self.nodes.append((line, tag, node_id))
        elif tag in ("h1", "title"):
            self.nodes.append((line, tag, node_id))
        elif tag == "label" and attr.get("for"):
            self.nodes.append((line, tag, attr["for"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag == "nav" and self._nav_depth:
            self._nav_depth -= 1


def parse_html(text: str, file: str, line_offset: int = 0) -> list[Node]:
    parser = _Parser()
    parser.feed(text)
    return [
        Node(file, line + line_offset, tag, node_id)
        for line, tag, node_id in parser.nodes
    ]


def html_ids(text: str, file: str) -> list[Node]:
    parser = _Parser()
    parser.feed(text)
    return [Node(file, line, "id", node_id) for line, node_id in parser.ids]


def _auth_template(source: str) -> tuple[str, int] | None:
    match = re.search(r"modalHtml\s*=\s*`(.*?)`;", source, re.DOTALL)
    if not match:
        return None
    return match.group(1), source[: match.start(1)].count("\n")


def collect_nodes(root: Path, public: Path | None = None) -> list[Node]:
    public = public or root / "template_core" / "metaopencoach_base" / "public"
    nodes: list[Node] = []
    for page in PAGES:
        path = public / page
        if path.exists():
            nodes += parse_html(path.read_text(encoding="utf-8", errors="replace"), page)

    auth = public / "auth.js"
    if auth.exists():
        source = auth.read_text(encoding="utf-8", errors="replace")
        template = _auth_template(source)
        if template:
            text, offset = template
            nodes += parse_html(text, "auth.js", offset)

    compiler = root / "src_python" / "app_builder_ui.py"
    if compiler.exists():
        nodes += _compiler_nodes(compiler)
    return nodes


def _compiler_nodes(path: Path) -> list[Node]:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    out: list[Node] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        attr = node.func.attr
        owner = getattr(node.func.value, "id", "")
        if owner == "messagebox" and attr.startswith("show"):
            out.append(Node(path.name, node.lineno, f"messagebox.{attr}"))
        elif attr in CTK_CLASSES:
            out.append(Node(path.name, node.lineno, attr))
    return out


def collect_ids(root: Path) -> list[Node]:
    public = root / "template_core" / "metaopencoach_base" / "public"
    out: list[Node] = []
    for page in PAGES:
        path = public / page
        if path.exists():
            out += html_ids(path.read_text(encoding="utf-8", errors="replace"), page)
    auth = public / "auth.js"
    if auth.exists():
        source = auth.read_text(encoding="utf-8", errors="replace")
        template = _auth_template(source)
        if template:
            text, offset = template
            out += [
                Node("auth.js", node.line + offset, "id", node.node_id)
                for node in html_ids(text, "auth.js")
            ]
    return out


def inventory_rows(root: Path) -> list[tuple[str, str, int]]:
    path = root / "docs" / "ui-redesign" / "00-inventario-elementi.md"
    out = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not ROW.match(line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        out.append((cells[0], cells[-1], number))
    return out


def inventory_descriptions(root: Path) -> dict[int, str]:
    path = root / "docs" / "ui-redesign" / "00-inventario-elementi.md"
    out = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not ROW.match(line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        out[number] = cells[1]
    return out


def inventory_citations(root: Path) -> list[tuple[str, int, int, int]]:
    """(file, prima riga, ultima riga, riga del documento)."""
    path = root / "docs" / "ui-redesign" / "00-inventario-elementi.md"
    citations = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not ROW.match(line):
            continue
        current = None
        for token in TOKEN.findall(line):
            match = CITE.fullmatch(token)
            if match:
                current = match.group(1)
                first = int(match.group(2))
                last = int(match.group(3) or first)
                citations.append((current, first, last, number))
                continue
            bare = BARE.fullmatch(token)
            if bare and current:
                first = int(bare.group(1))
                last = int(bare.group(2) or first)
                citations.append((current, first, last, number))
    return citations


def row_citations(root: Path, row_line: int) -> list[tuple[str, int, int]]:
    return [
        (name, first, last)
        for name, first, last, number in inventory_citations(root)
        if number == row_line
    ]


def resolving_citations(
    citations: list[tuple[str, int, int]], nodes: list[Node]
) -> list[tuple[str, int, int]]:
    """Citazioni che contengono almeno un nodo reale."""
    return [
        (name, first, last)
        for name, first, last in citations
        if any(node.file == name and first <= node.line <= last for node in nodes)
    ]


def uncovered_nodes(nodes: list[Node], citations: list[tuple[str, int, int, int]]) -> list[Node]:
    return [
        node
        for node in nodes
        if not any(
            cited == node.file and first <= node.line <= last
            for cited, first, last, _ in citations
        )
    ]


def rows_without_node(
    root: Path, nodes: list[Node] | None = None
) -> list[tuple[str, int]]:
    """Righe con un'àncora a codice UI che non risolve ad alcun nodo."""
    nodes = collect_nodes(root) if nodes is None else nodes
    descriptions = inventory_descriptions(root)
    out = []
    for element_id, _placement, row_line in inventory_rows(root):
        # Si controllano solo le righe che descrivono un tag HTML: le righe di
        # comportamento (JS, CSS, classi) non hanno un nodo DOM da risolvere.
        if not re.search(r"<[a-z][^>]*>", descriptions.get(row_line, "")):
            continue
        citations = row_citations(root, row_line)
        if not citations:
            continue
        if not resolving_citations(citations, nodes):
            out.append((element_id, row_line))
    return out


def duplicate_ids(ids: list[Node]) -> list[str]:
    seen: Counter[tuple[str, str]] = Counter((node.file, node.node_id) for node in ids)
    return [
        f"{file}#{node_id} ({count})"
        for (file, node_id), count in sorted(seen.items())
        if count > 1
    ]


def duplicate_row_ids(root: Path) -> list[str]:
    seen = Counter(element_id for element_id, _placement, _line in inventory_rows(root))
    return [f"{element_id} ({count})" for element_id, count in sorted(seen.items()) if count > 1]
