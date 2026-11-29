"""Round-trip test, Python side (SDT-DATA-001).

Every example in schema/examples/ must pass or fail exactly as its file name says, with BOTH the
generated Pydantic model and a reference JSON Schema validator (jsonschema, draft 2020-12).
contract-tests/roundtrip.test.ts checks the same files with the generated Zod schemas, so all three
agree on every example.

Run: uv run --no-project --with pydantic==2.14.4 --with jsonschema==4.26.0 python -m unittest discover -s contract-tests
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import ValidationError
from referencing import Registry, Resource

PKG = Path(__file__).resolve().parents[1]
SCHEMA_DIR = PKG / "schema"
EXAMPLES = SCHEMA_DIR / "examples"
GEN_PY = PKG / "generated" / "py"


def _load_generated():
    spec = importlib.util.spec_from_file_location(
        "sdt_world_data", GEN_PY / "__init__.py", submodule_search_locations=[str(GEN_PY)]
    )
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["sdt_world_data"] = pkg
    spec.loader.exec_module(pkg)
    return pkg


_load_generated()
SCHEMAS = {p.name.removesuffix(".schema.json"): json.loads(p.read_text(encoding="utf-8"))
           for p in sorted(SCHEMA_DIR.glob("*.schema.json"))}
REGISTRY = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in SCHEMAS.values())


def model_for(name: str):
    module = importlib.import_module(f"sdt_world_data.{name.replace('-', '_')}")
    return getattr(module, "".join(part.capitalize() for part in name.split("-")))


def _expect(file: Path) -> bool:
    return ".valid." in file.name


class TestExamples(unittest.TestCase):

    def test_every_schema_has_valid_and_invalid_example(self):
        names = {f.name for f in EXAMPLES.glob("*.json")}
        for name in SCHEMAS:
            self.assertIn(f"{name}.valid.json", names)
            self.assertTrue(any(n.startswith(f"{name}.invalid-") for n in names), f"{name}: no invalid example")

    def test_pydantic_matches_file_name(self):
        for file in sorted(EXAMPLES.glob("*.json")):
            name = file.name.split(".")[0]
            with self.subTest(file=file.name):
                data = json.loads(file.read_text(encoding="utf-8"))
                try:
                    model_for(name).model_validate(data)
                    ok, err = True, ""
                except ValidationError as exc:
                    ok, err = False, str(exc.errors()[0])
                self.assertEqual(ok, _expect(file), err)

    def test_reference_validator_matches_file_name(self):
        for file in sorted(EXAMPLES.glob("*.json")):
            name = file.name.split(".")[0]
            with self.subTest(file=file.name):
                validator = Draft202012Validator(SCHEMAS[name], registry=REGISTRY)
                errors = list(validator.iter_errors(json.loads(file.read_text(encoding="utf-8"))))
                self.assertEqual(not errors, _expect(file), errors[0].message if errors else "")

    def test_valid_examples_round_trip_through_pydantic(self):
        """model_validate -> model_dump(by_alias) gives back the same JSON for every valid example."""
        for file in sorted(EXAMPLES.glob("*.valid.json")):
            name = file.name.split(".")[0]
            with self.subTest(file=file.name):
                data = json.loads(file.read_text(encoding="utf-8"))
                dumped = model_for(name).model_validate(data).model_dump(mode="json", by_alias=True, exclude_unset=True)
                self.assertEqual(dumped, data)

    def test_generated_agent_hub_catalog_matches_contract(self):
        """The committed Agent Hub catalog (tools/agent-hub/hub.py build) validates in both validators."""
        data = json.loads((PKG / "agent-hub" / "catalog.json").read_text(encoding="utf-8"))
        model_for("agent-hub").model_validate(data)
        errors = list(Draft202012Validator(SCHEMAS["agent-hub"], registry=REGISTRY).iter_errors(data))
        self.assertEqual(errors, [], errors[0].message if errors else "")

    def test_schemas_are_valid_and_strict(self):
        for name, schema in SCHEMAS.items():
            with self.subTest(schema=name):
                Draft202012Validator.check_schema(schema)
                self.assertEqual(schema.get("additionalProperties"), False, f"{name}: top level must be closed")


if __name__ == "__main__":
    unittest.main()
