"""Generate Pydantic v2 models from packages/world-data/schema/*.schema.json (SDT-DATA-001, ADR-004).

Run by scripts/codegen.mjs inside `uv run --no-project --with datamodel-code-generator==<pin>`;
not meant to be run by hand. Usage: python gen_py.py <schema_dir> <out_dir> <header>
One module per schema; external $refs (repo-list -> repo) are resolved by the generator.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from datamodel_code_generator.__main__ import main as dmc_main

ARGS = [
    "--input-file-type", "jsonschema",
    "--output-model-type", "pydantic_v2.BaseModel",
    "--target-python-version", "3.12",
    "--formatters", "builtin",          # no black/isort: output depends only on the pinned generator
    "--disable-timestamp",
    "--use-double-quotes",
    "--enum-field-as-literal", "all",
    "--use-standard-collections",
    "--use-union-operator",
    "--field-constraints",
    "--strict-types", "str", "int", "float", "bool",  # same strictness as Zod: no "5" -> 5 coercion
    "--use-schema-description",
    "--use-field-description",
]


def module_name(schema_file: str) -> str:
    return schema_file.removesuffix(".schema.json").replace("-", "_")


def class_name(schema_file: str) -> str:
    """Root model name: the PascalCase file name, same as the Zod type (repo-list -> RepoList)."""
    return "".join(part.capitalize() for part in schema_file.removesuffix(".schema.json").split("-"))


def main() -> int:
    schema_dir, out_dir, header = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
    out_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(schema_dir)  # keeps the "filename:" line in each header relative
    names = sorted(p.name for p in schema_dir.glob("*.schema.json"))
    for name in names:
        target = out_dir / f"{module_name(name)}.py"
        code = dmc_main(["--input", name, "--output", str(target), "--class-name", class_name(name), *ARGS])
        if code not in (0, None):
            print(f"datamodel-codegen failed on {name} (exit {code})", file=sys.stderr)
            return 1
        body = target.read_text(encoding="utf-8").replace("\r\n", "\n")
        target.write_bytes((f"# {header}\n" + body).encode("utf-8"))
    init = "".join(f"from . import {module_name(n)}\n" for n in names)
    (out_dir / "__init__.py").write_bytes(
        (f"# {header}\n\"\"\"Pydantic v2 models generated from packages/world-data/schema.\"\"\"\n" + init).encode("utf-8")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
