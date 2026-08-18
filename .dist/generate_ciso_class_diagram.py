from __future__ import annotations

import ast
import html
import math
import re
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUT_DIR = ROOT / ".dist"

RELATION_FIELDS = {
    "ForeignKey": "FK",
    "OneToOneField": "O2O",
    "ManyToManyField": "M2M",
}


def field_type(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call):
        fn = node.func
        if isinstance(fn, ast.Attribute):
            return fn.attr
        if isinstance(fn, ast.Name):
            return fn.id
    return None


def expr_to_name(node: ast.AST | None) -> str:
    if node is None:
        return ""
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = expr_to_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Subscript):
        return expr_to_name(node.value)
    return ""


def clean_target(target: str) -> str:
    if target in {"self", "'self'", '"self"'}:
        return "self"
    if "." in target and not target.startswith("settings."):
        return target.split(".")[-1]
    if target == "settings.AUTH_USER_MODEL":
        return "User"
    return target.strip("'\"")


def safe_id(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", value)


def is_backend_model_path(path: Path) -> bool:
    if ".venv" in path.parts or "migrations" in path.parts:
        return False
    return path.name == "models.py" and path.is_file()


def parse_models() -> tuple[list[dict], list[dict]]:
    classes: list[dict] = []
    relations: list[dict] = []

    for path in sorted(BACKEND.rglob("models.py")):
        if not is_backend_model_path(path):
            continue
        app = path.parent.relative_to(BACKEND).as_posix().replace("/", ".")
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            source = path.read_text(encoding="latin-1")

        # Some local files may contain old Python 2-style exception syntax.
        # We normalize the source only in memory so the diagram can include these models
        # without modifying the application code.
        source = re.sub(
            r"except\s+([A-Za-z_][\w.]*)\s*,\s*([A-Za-z_][\w.]*)\s*:",
            r"except (\1, \2):",
            source,
        )

        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue

        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue

            fields: list[str] = []
            rels_for_class: list[dict] = []

            for stmt in node.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                if not stmt.targets or not isinstance(stmt.targets[0], ast.Name):
                    continue
                name = stmt.targets[0].id
                ftype = field_type(stmt.value)
                if not ftype:
                    continue
                fields.append(f"{name}: {ftype}")
                if ftype in RELATION_FIELDS and isinstance(stmt.value, ast.Call):
                    target = ""
                    if stmt.value.args:
                        target = expr_to_name(stmt.value.args[0])
                    target = clean_target(target)
                    if target:
                        if target == "self":
                            target = node.name
                        rel = {
                            "source_app": app,
                            "source": node.name,
                            "field": name,
                            "type": RELATION_FIELDS[ftype],
                            "target": target,
                        }
                        rels_for_class.append(rel)

            # Keep classes that look like Django models: they declare fields or relations.
            if fields:
                cls = {
                    "app": app,
                    "name": node.name,
                    "fields": fields,
                    "path": str(path.relative_to(ROOT)),
                }
                classes.append(cls)
                relations.extend(rels_for_class)

    class_names = {c["name"] for c in classes}
    for rel in relations:
        rel["target_known"] = rel["target"] in class_names

    return classes, relations


def generate_report(classes: list[dict], relations: list[dict]) -> str:
    by_app: dict[str, list[dict]] = defaultdict(list)
    for cls in classes:
        by_app[cls["app"]].append(cls)

    lines = [
        "# CISO Assistant - Diagramme de classes",
        "",
        f"Classes détectées: {len(classes)}",
        f"Associations détectées: {len(relations)}",
        "",
        "## Classes",
        "",
    ]
    for app, app_classes in sorted(by_app.items()):
        lines.append(f"### {app}")
        for cls in sorted(app_classes, key=lambda x: x["name"]):
            lines.append(f"- {cls['name']} ({cls['path']})")
        lines.append("")

    lines.extend(["## Associations", ""])
    for rel in sorted(relations, key=lambda x: (x["source"], x["field"])):
        known = "" if rel["target_known"] else " [cible externe/string]"
        lines.append(
            f"- {rel['source']}.{rel['field']} --{rel['type']}--> {rel['target']}{known}"
        )
    lines.append("")
    return "\n".join(lines)


def generate_html(classes: list[dict], relations: list[dict]) -> str:
    by_app: dict[str, list[dict]] = defaultdict(list)
    for cls in classes:
        by_app[cls["app"]].append(cls)

    class_rows = []
    for app, app_classes in sorted(by_app.items()):
        class_rows.append(
            f"<tr class='app'><td colspan='3'>{html.escape(app)}</td></tr>"
        )
        for cls in sorted(app_classes, key=lambda x: x["name"]):
            fields = "<br>".join(html.escape(f) for f in cls["fields"][:12])
            if len(cls["fields"]) > 12:
                fields += f"<br>... +{len(cls['fields']) - 12}"
            class_rows.append(
                "<tr>"
                f"<td>{html.escape(cls['name'])}</td>"
                f"<td>{fields}</td>"
                f"<td>{html.escape(cls['path'])}</td>"
                "</tr>"
            )

    rel_rows = []
    for rel in sorted(relations, key=lambda x: (x["source"], x["field"])):
        rel_rows.append(
            "<tr>"
            f"<td>{html.escape(rel['source'])}</td>"
            f"<td>{html.escape(rel['field'])}</td>"
            f"<td>{html.escape(rel['type'])}</td>"
            f"<td>{html.escape(rel['target'])}</td>"
            "</tr>"
        )

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>CISO Assistant - Diagramme de classes</title>
<style>
body {{ font-family: Arial, sans-serif; color: #172033; margin: 32px; }}
h1 {{ color: #4637d1; }}
h2 {{ margin-top: 32px; color: #312e81; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 12px; }}
th, td {{ border: 1px solid #d7dce8; padding: 7px 9px; vertical-align: top; font-size: 12px; }}
th {{ background: #ede9fe; text-align: left; }}
.app td {{ background: #f4f4f5; font-weight: bold; color: #312e81; }}
.summary {{ background: #f8fafc; padding: 12px 16px; border-radius: 8px; }}
</style>
</head>
<body>
<h1>CISO Assistant - Diagramme de classes</h1>
<div class="summary">
<p><strong>Classes détectées :</strong> {len(classes)}</p>
<p><strong>Associations détectées :</strong> {len(relations)}</p>
<p>Source : fichiers <code>backend/**/models.py</code>, hors <code>.venv</code> et migrations.</p>
</div>
<h2>Classes</h2>
<table>
<thead><tr><th>Classe</th><th>Champs détectés</th><th>Fichier</th></tr></thead>
<tbody>
{''.join(class_rows)}
</tbody>
</table>
<h2>Associations</h2>
<table>
<thead><tr><th>Source</th><th>Champ</th><th>Type</th><th>Cible</th></tr></thead>
<tbody>
{''.join(rel_rows)}
</tbody>
</table>
</body>
</html>"""


def generate_svg(classes: list[dict], relations: list[dict]) -> str:
    by_app: dict[str, list[dict]] = defaultdict(list)
    for cls in classes:
        by_app[cls["app"]].append(cls)

    apps = sorted(by_app)
    cols = 4
    app_w = 420
    row_h = 54
    app_header_h = 42
    gap_x = 40
    gap_y = 42

    app_heights = {
        app: app_header_h + len(by_app[app]) * row_h + 28 for app in apps
    }
    rows = math.ceil(len(apps) / cols)
    row_heights = []
    for r in range(rows):
        row_apps = apps[r * cols : (r + 1) * cols]
        row_heights.append(max(app_heights[a] for a in row_apps))

    width = cols * app_w + (cols + 1) * gap_x
    height = 100 + sum(row_heights) + (rows + 1) * gap_y

    class_pos: dict[str, tuple[int, int]] = {}
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        "<marker id='arrow' markerWidth='10' markerHeight='10' refX='9' refY='3' orient='auto' markerUnits='strokeWidth'>",
        "<path d='M0,0 L0,6 L9,3 z' fill='#6b7280' />",
        "</marker>",
        "</defs>",
        "<rect width='100%' height='100%' fill='#ffffff'/>",
        "<text x='40' y='44' font-size='26' font-family='Arial' font-weight='700' fill='#4338ca'>CISO Assistant - Diagramme de classes</text>",
        f"<text x='40' y='72' font-size='14' font-family='Arial' fill='#475569'>{len(classes)} classes - {len(relations)} associations détectées</text>",
    ]

    y_start = 100 + gap_y
    for idx, app in enumerate(apps):
        r = idx // cols
        c = idx % cols
        x = gap_x + c * (app_w + gap_x)
        y = y_start + sum(row_heights[:r]) + r * gap_y
        h = app_heights[app]
        elements.append(
            f"<rect x='{x}' y='{y}' width='{app_w}' height='{h}' rx='12' fill='#f8fafc' stroke='#cbd5e1'/>"
        )
        elements.append(
            f"<rect x='{x}' y='{y}' width='{app_w}' height='{app_header_h}' rx='12' fill='#ede9fe' stroke='#cbd5e1'/>"
        )
        elements.append(
            f"<text x='{x + 14}' y='{y + 27}' font-size='15' font-family='Arial' font-weight='700' fill='#312e81'>{html.escape(app)}</text>"
        )
        for j, cls in enumerate(sorted(by_app[app], key=lambda item: item["name"])):
            cy = y + app_header_h + j * row_h + 12
            node_id = f"{app}.{cls['name']}"
            class_pos[cls["name"]] = (x + app_w // 2, cy + 18)
            elements.append(
                f"<rect x='{x + 12}' y='{cy}' width='{app_w - 24}' height='42' rx='8' fill='#ffffff' stroke='#d7dce8'/>"
            )
            elements.append(
                f"<text x='{x + 24}' y='{cy + 18}' font-size='13' font-family='Arial' font-weight='700' fill='#111827'>{html.escape(cls['name'])}</text>"
            )
            field_count = len(cls["fields"])
            elements.append(
                f"<text x='{x + 24}' y='{cy + 34}' font-size='10' font-family='Arial' fill='#64748b'>{field_count} champs</text>"
            )

    # Draw only known target relation lines, with low opacity to keep the full diagram readable.
    for rel in relations:
        if not rel["target_known"]:
            continue
        src = class_pos.get(rel["source"])
        dst = class_pos.get(rel["target"])
        if not src or not dst or src == dst:
            continue
        x1, y1 = src
        x2, y2 = dst
        color = {"FK": "#2563eb", "O2O": "#16a34a", "M2M": "#dc2626"}.get(rel["type"], "#6b7280")
        elements.append(
            f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{color}' stroke-width='1.2' stroke-opacity='0.22' marker-end='url(#arrow)'/>"
        )

    legend_y = height - 28
    elements.append(f"<text x='40' y='{legend_y}' font-size='12' font-family='Arial' fill='#475569'>Légende : FK=ForeignKey, O2O=OneToOneField, M2M=ManyToManyField. Le détail complet est dans le rapport HTML/TXT.</text>")
    elements.append("</svg>")
    return "\n".join(elements)


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    classes, relations = parse_models()

    (OUT_DIR / "ciso_assistant_class_diagram_report.txt").write_text(
        generate_report(classes, relations), encoding="utf-8"
    )
    (OUT_DIR / "ciso_assistant_class_diagram_report.html").write_text(
        generate_html(classes, relations), encoding="utf-8"
    )
    (OUT_DIR / "ciso_assistant_class_diagram.svg").write_text(
        generate_svg(classes, relations), encoding="utf-8"
    )

    print(f"classes={len(classes)}")
    print(f"relations={len(relations)}")
    print(OUT_DIR / "ciso_assistant_class_diagram.svg")
    print(OUT_DIR / "ciso_assistant_class_diagram_report.html")
    print(OUT_DIR / "ciso_assistant_class_diagram_report.txt")


if __name__ == "__main__":
    main()
