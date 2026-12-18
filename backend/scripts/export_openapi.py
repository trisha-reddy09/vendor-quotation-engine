"""Write the OpenAPI specification and a Markdown endpoint reference into docs/.

Usage, from the backend folder:
    python -m scripts.export_openapi
"""

import json
from pathlib import Path

from app.main import app

DOCS = Path(__file__).resolve().parents[2] / "docs"


def main() -> None:
    spec = app.openapi()
    (DOCS / "openapi.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")

    by_tag: dict[str, list[tuple[str, str, str]]] = {}
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            tag = (op.get("tags") or ["Other"])[0]
            by_tag.setdefault(tag, []).append((method.upper(), path, op.get("summary", "")))

    lines = [f"# API reference - {spec['info']['title']} v{spec['info']['version']}", "",
             "Generated from the live OpenAPI schema by `python -m scripts.export_openapi`.",
             "Interactive docs: `/docs` (Swagger UI) and `/redoc`.", ""]
    order = [t["name"] for t in spec.get("tags", [])]
    total = 0
    for tag in sorted(by_tag, key=lambda t: order.index(t) if t in order else 99):
        lines += [f"## {tag}", "", "| Method | Path | Summary |", "|---|---|---|"]
        for method, path, summary in by_tag[tag]:
            lines.append(f"| {method} | `{path}` | {summary} |")
            total += 1
        lines.append("")
    lines.insert(3, f"**{total} endpoints** in {len(by_tag)} groups.\n")
    (DOCS / "api-reference.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote docs/openapi.json and docs/api-reference.md ({total} endpoints)")


if __name__ == "__main__":
    main()
