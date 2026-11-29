// Round-trip test, TypeScript side (SDT-DATA-001). Every example in schema/examples/ must pass or fail
// the generated Zod schema exactly as its file name says: <name>.valid.json passes, <name>.invalid-*.json
// fails. contract-tests/test_roundtrip.py checks the same files with Pydantic and a reference validator.
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import * as generated from "../generated/ts/index.ts";

const PKG = join(dirname(fileURLToPath(import.meta.url)), "..");
const SCHEMA_DIR = join(PKG, "schema");
const EXAMPLES = join(SCHEMA_DIR, "examples");
const camel = (n: string) => n.replace(/-([a-z])/g, (_: string, c: string) => c.toUpperCase());
const schemaNames = readdirSync(SCHEMA_DIR).filter((f) => f.endsWith(".schema.json")).map((f) => f.replace(".schema.json", ""));
const examples = readdirSync(EXAMPLES).filter((f) => f.endsWith(".json")).sort();

type Parser = { safeParse: (v: unknown) => { success: boolean; error?: { issues: unknown[] } } };
const zodFor = (name: string): Parser => {
  const z = (generated as Record<string, unknown>)[`${camel(name)}Schema`];
  assert.ok(z, `no generated Zod schema for ${name}`);
  return z as Parser;
};

test("every schema has a valid and an invalid example", () => {
  for (const name of schemaNames) {
    assert.ok(examples.includes(`${name}.valid.json`), `${name}: missing ${name}.valid.json`);
    assert.ok(examples.some((f) => f.startsWith(`${name}.invalid-`)), `${name}: missing ${name}.invalid-*.json`);
  }
});

test("zod: the committed Agent Hub catalog validates", () => {
  const catalog = JSON.parse(readFileSync(join(PKG, "agent-hub", "catalog.json"), "utf8"));
  const result = zodFor("agent-hub").safeParse(catalog);
  assert.ok(result.success, JSON.stringify(result.error?.issues?.[0] ?? null));
});

for (const file of examples) {
  const name = file.split(".")[0];
  const expectValid = file.includes(".valid.");
  test(`zod: ${file} ${expectValid ? "passes" : "fails"}`, () => {
    const data = JSON.parse(readFileSync(join(EXAMPLES, file), "utf8"));
    const result = zodFor(name).safeParse(data);
    assert.equal(result.success, expectValid, JSON.stringify(result.error?.issues?.[0] ?? null));
  });
}
