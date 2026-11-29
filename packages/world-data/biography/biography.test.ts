// Field-level test for the biography bundle (SDT-DATA-002). Every entry is compared with a local clone of the
// portfolio (not vendored, R16: $SDT_PORTFOLIO_DIR or example_code/core/portfolio-legacy). Without the clone,
// the source comparisons are skipped with a reason; the bundle, privacy and asset checks always run. The source is read here with plain regular expressions so the test does not share the extractor's
// parser. Only the last test runs the extractor (and so needs @babel/parser, fetched into a temp folder).
// Run from packages/world-data: node --test biography/biography.test.ts
// This repository is PUBLIC: all sample values below are fictional. Never paste real contact data or the
// names of other people into this file; the privacy tests read them from the source at run time.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { biographySchema } from "../generated/ts/index.ts";

const BUNDLE = dirname(fileURLToPath(import.meta.url));
const REPO = join(BUNDLE, "..", "..", "..");
const CLONE = process.env.SDT_PORTFOLIO_DIR || join(REPO, "example_code", "core", "portfolio-legacy");
const PORTFOLIO = join(CLONE, "src");
const needsSource = { skip: existsSync(PORTFOLIO) ? false : "portfolio clone not present (not vendored, R16)" };
const EXTRACTOR = join(REPO, "scripts", "extract-portfolio.mjs");

const text = (path: string) => readFileSync(path, "utf8").replace(/\r\n/g, "\n");
const source = (name: string) => text(join(PORTFOLIO, name));
const sha256 = (data: Buffer | string) => createHash("sha256").update(data).digest("hex");
const trimmedList = (list: string) => list.split(",").map((item) => item.trim()).filter(Boolean);

const bundleText = text(join(BUNDLE, "biography.json"));
const licenceText = text(join(BUNDLE, "licences.json"));
const bio = JSON.parse(bundleText);
const licences: any[] = JSON.parse(licenceText);

test("biography.json validates against the generated Zod schema", () => {
  const result = biographySchema.safeParse(bio);
  assert.ok(result.success, JSON.stringify(result.error?.issues?.slice(0, 3)));
});

test("ids are unique inside each section", () => {
  for (const section of ["education", "experience", "projects", "certifications"]) {
    const ids = bio[section].map((entry: any) => entry.id);
    assert.equal(new Set(ids).size, ids.length, section);
  }
});

test("education: each entry matches its <EducationItem> in Education.jsx", needsSource, () => {
  const items = [...source("components/Education.jsx").matchAll(/<EducationItem\s+([\s\S]*?)\/>/g)].map((m) =>
    Object.fromEntries([...m[1].matchAll(/(\w+)="([^"]*)"/g)].map((a) => [a[1], a[2]])),
  );
  assert.equal(bio.education.length, items.length);
  items.forEach((item, i) => {
    const entry = bio.education[i];
    assert.equal(`${entry.start} - ${entry.end}`, item.years, entry.id);
    assert.equal(entry.field ? `${entry.degree} in ${entry.field}` : entry.degree, item.degree, entry.id);
    assert.equal(entry.location ? `${entry.institution}, ${entry.location}` : entry.institution, item.institute, entry.id);
    const grade = item.grade.trim();
    assert.deepEqual(entry.highlights, grade.endsWith(":") ? [] : [grade], entry.id);
  });
  assert.deepEqual(bio.education.map((e: any) => e.era), ["msc", "btech", "school", "school"]);
});

test("experience: each entry matches its card in Experience.jsx", needsSource, () => {
  // A card's own keys are indented 8 spaces, role block titles 12 and section titles 16.
  const cards = source("components/Experience.jsx").split(/^ {8}caption: /m).slice(1);
  assert.equal(bio.experience.length, cards.length);
  const month = (value: string) => {
    const [year, number] = value.split("-");
    return `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(number) - 1]} ${year}`;
  };
  cards.forEach((card, i) => {
    const entry = bio.experience[i];
    const own = (key: string) => new RegExp(`^ {8}${key}: "(.*)",$`, "m").exec(card)?.[1];
    assert.equal(entry.organisation, /^"(.*)",/.exec(card)?.[1]);
    assert.equal(entry.role, own("title"), entry.id);
    assert.equal(`${month(entry.start)} - ${entry.end ? month(entry.end) : "Present"}`, own("period"), entry.id);
    const nested = [...card.matchAll(/^(?: {12}| {16})title: "(.*)",?$/gm)].map((m) => m[1]);
    const description = own("description");
    assert.deepEqual(entry.highlights, [...(description ? [description] : []), ...nested], entry.id);
    assert.equal(entry.location, null, "the portfolio gives no job locations");
    assert.deepEqual(entry.skills, [], "the portfolio gives no per-job skills");
  });
});

/** The project objects of Projects.jsx, in source order. */
function sourceProjects() {
  const file = source("components/Projects.jsx");
  const imports = new Map([...file.matchAll(/^import (\w+) from '\.\.\/(Images\/[^']+)';/gm)].map((m) => [m[1], m[2]]));
  return file.split(/^ {8}name: /m).slice(1).map((chunk) => {
    const field = (key: string, indent = 8) => new RegExp(`^ {${indent}}${key}: "(.*)",?\\s*$`, "m").exec(chunk)?.[1];
    const refs = /^ {8}(?:images: \[([^\]]*)\]|image: (\w+)),?\s*$/m.exec(chunk);
    return {
      title: /^"(.*)",/.exec(chunk)![1].trim(),
      objective: field("objective")!,
      tools: field("tools")!,
      category: field("category")!,
      liveLink: field("liveLink"),
      repoLink: field("repoLink"),
      challenge: field("challenge", 10)!,
      images: trimmedList(refs?.[1] ?? refs?.[2] ?? "").map((name) => imports.get(name)).filter(Boolean) as string[],
    };
  });
}

test("projects: each entry matches its object in Projects.jsx", needsSource, () => {
  const all = sourceProjects();
  const published = all.filter((p) => p.category !== "soliton");
  assert.ok(published.length < all.length, "expected confidential projects in the source");
  assert.deepEqual(bio.projects.map((p: any) => p.title), published.map((p) => p.title));

  for (const entry of bio.projects) {
    const index = all.findIndex((p) => p.title === entry.title);
    const from = all[index];
    const earlier = all.slice(0, index);

    // The objective, unless it was copied from an earlier project; then this project's own challenge text.
    const copiedObjective = earlier.some((p) => p.objective === from.objective);
    assert.equal(entry.summary, (copiedObjective ? from.challenge : from.objective).trim(), entry.id);

    const copiedTools = earlier.some((p) => p.tools === from.tools);
    assert.deepEqual(entry.tech, copiedTools ? [] : trimmedList(from.tools.replace(/\.$/, "")), entry.id);

    if (entry.url !== null) {
      assert.equal(entry.url, from.liveLink, entry.id);
      assert.ok(!earlier.some((p) => p.liveLink === entry.url), `${entry.id}: link copied from an earlier project`);
    }
    if (entry.repo !== null) {
      assert.equal(from.repoLink?.toLowerCase(), `https://github.com/sudeeparyan/${entry.repo}`.toLowerCase(), entry.id);
    }
    if (entry.image !== null) {
      const row = licences.find((r) => r.file === entry.image);
      assert.ok(row, `${entry.id}: no licence row`);
      assert.ok(from.images.some((path) => row.source.endsWith(`:src/${path}`)), `${entry.id}: image of another project`);
    }
  }
});

// Which links and images are published is a reviewed decision. A change here needs a new review.
test("projects: exactly the reviewed repos, links and images are published", () => {
  const having = (key: string) => bio.projects.filter((p: any) => p[key] !== null).map((p: any) => p.id);
  assert.deepEqual(bio.projects.map((p: any) => p.repo).filter(Boolean), [
    "AI_Knowledge_Base", "SudeepCart", "S-Movies", "WeatherApp.github.io", "Planner_final",
  ]);
  assert.deepEqual(having("url"), [
    "ai-academy", "ai-knowledge-base", "ai-notebook", "ai-solution-builder", "s-cart-e-commerce-prototype",
  ]);
  assert.deepEqual(having("image"), [
    "ai-knowledge-base", "ai-notebook", "ai-solution-builder", "ai-finance", "self-driving-rover",
  ]);
});

test("projects: nothing from a held-back project is in the bundle", needsSource, () => {
  const lower = bundleText.toLowerCase();
  for (const held of sourceProjects().filter((p) => p.category === "soliton")) {
    // Compare without printing the value, so a failure does not copy it into a CI log.
    for (const [key, value] of Object.entries({ title: held.title, objective: held.objective, challenge: held.challenge })) {
      assert.ok(!lower.includes(value.toLowerCase()), `a held-back project ${key} is in the bundle`);
    }
  }
});

test("skills: groups match Skills.jsx", needsSource, () => {
  const expected = [...source("components/Skills.jsx").matchAll(/title: "([^"]*)",\s*skills: \[([^\]]*)\]/g)].map((m) => ({
    group: m[1],
    items: [...m[2].matchAll(/"([^"]*)"/g)].map((s) => s[1].trim()),
  }));
  assert.ok(expected.length > 0);
  assert.deepEqual(bio.skill_groups, expected);
});

test("certifications: each entry matches its line in dashboard.jsx", needsSource, () => {
  const file = source("dashboard.jsx");
  const block = file.slice(file.indexOf("const certificatesData = ["), file.indexOf("const publicationsData = ["));
  const lines = [...block.matchAll(/\{ href: "([^"]+)", title: "([^"]+)"/g)].map((m) => ({ href: m[1], title: m[2] }));
  const issuers: Record<string, string> = {
    "coursera.org": "Coursera",
    "www.edureka.co": "Edureka",
    "learn.microsoft.com": "Microsoft",
    "learn.deeplearning.ai": "DeepLearning.AI",
    "academy.langchain.com": "LangChain Academy",
  };
  assert.equal(bio.certifications.length, lines.length);
  lines.forEach((line, i) => {
    const entry = bio.certifications[i];
    const shared = lines.filter((other) => other.href === line.href).length > 1;
    assert.equal(entry.name, line.title);
    assert.equal(entry.url, shared ? null : line.href, entry.id);
    assert.equal(entry.issuer, issuers[new URL(line.href).hostname], entry.id);
    assert.equal(entry.date, null, "the portfolio gives no certificate dates");
  });
});

test("person: matches VISION.md §4 and the profile links in Contact.jsx", needsSource, () => {
  const { name, headline, summary, location, links } = bio.person;
  assert.ok(text(join(REPO, "VISION.md")).includes(`**${name}** — ${summary}\n`));
  assert.ok(summary.startsWith(`${headline} specializing in `));
  assert.ok(source("components/IntroSilde.jsx").includes(name.replace(/^G\. /, "")));
  const contact = source("components/Contact.jsx");
  assert.deepEqual(links.map((l: any) => l.label), ["GitHub", "LinkedIn"]);
  for (const link of links) {
    assert.ok(contact.includes(`<a href="${link.url}" target="_blank" rel="noopener noreferrer" aria-label="${link.label}"`), link.label);
  }
  assert.ok(contact.includes(`!2s${encodeURIComponent(location)}!`), "location is the city and country of the map link");
});

const DETECTORS: Record<string, RegExp> = {
  "e-mail address": /[\w.+-]+(?:@|%40)[\w-]+(?:\.[\w-]+)+/i,
  "international phone number": /\+\d[\d\s().-]{7,}\d/,
  "long digit run": /(?<![A-Za-z0-9])\d{10,}(?![A-Za-z0-9])/,
  "grouped phone number": /(?<![\w-])\(?\d{3,5}\)?[\s.-]\d{3}[\s.-]?\d{3,4}(?![\w-])/,
  "phone or messaging link": /\b(?:tel|mailto|sms):|wa\.me|whatsapp/i,
  "street address": /\b\d{1,5}[A-Za-z]?,?\s+(?:[A-Z][\w'.-]*\s+){0,4}(?:Street|St\.|Road|Rd\.|Avenue|Ave\.|Lane|Drive|Boulevard|Nagar|Colony|Apartments?)\b/,
  "postal code": /\b[AC-FHKNPRTV-Y]\d{2} ?[0-9AC-FHKNPRTV-Y]{4}\b|\b(?:Eircode|PIN ?code|post ?code|ZIP code)\b/,
};

test("privacy: the detectors catch fictional samples", () => {
  // Joined at run time, so a repo-wide privacy scan does not flag this file.
  const samples: Record<string, string> = {
    "e-mail address": ["jane.doe", "example.com"].join("@"),
    "international phone number": ["+353", "1", "000", "0000"].join(" "),
    "long digit run": "call 0000000000",
    "grouped phone number": "000 000 0000",
    "phone or messaging link": "https://wa.me/0",
    "street address": "12 Example Street",
    "postal code": "D00 X000",
  };
  for (const [label, pattern] of Object.entries(DETECTORS)) assert.match(samples[label], pattern, label);
});

test("privacy: no e-mail, phone number or street address in the bundle", () => {
  for (const [file, content] of [["biography.json", bundleText], ["licences.json", licenceText]]) {
    for (const [label, pattern] of Object.entries(DETECTORS)) {
      assert.ok(!pattern.test(content), `${file} contains a ${label}`);
    }
  }
});

test("privacy: the contact details and other people named in the source are not in the bundle", needsSource, () => {
  const everything = `${bundleText}\n${licenceText}`.toLowerCase();
  const digits = everything.replace(/\D/g, "");
  for (const [, scheme, value] of source("components/Contact.jsx").matchAll(/href="(tel:|mailto:|https:\/\/wa\.me\/)([^"]+)"/g)) {
    // Messages never include the value.
    if (scheme === "mailto:") assert.ok(!everything.includes(value.toLowerCase()), "the contact e-mail is in the bundle");
    else assert.ok(!digits.includes(value.replace(/\D/g, "").slice(-10)), "the contact number is in the bundle");
  }
  const file = source("dashboard.jsx");
  const letters = file.slice(file.indexOf("const lorData = ["), file.indexOf("// Combined data"));
  const referees = [...letters.matchAll(/title: "([^"(]+)\(/g)].map((m) => m[1]);
  assert.ok(referees.length > 0, "expected the recommendation list in the source");
  for (const referee of referees) {
    for (const part of referee.split(/[\s.]+/).filter((word) => word.length >= 5)) {
      assert.ok(!everything.includes(part.toLowerCase()), "a referee's name is in the bundle");
    }
  }
});

/** Names of PNG chunks or JPEG segments that can carry personal metadata. */
function metadata(data: Buffer): string[] {
  const found: string[] = [];
  if (data[0] === 0xff && data[1] === 0xd8) {
    for (let at = 2; at + 4 <= data.length && data[at] === 0xff && data[at + 1] !== 0xda; at += 2 + data.readUInt16BE(at + 2)) {
      if (data[at + 1] === 0xe1) found.push("APP1 (EXIF/XMP)");
      if (data[at + 1] === 0xed) found.push("APP13 (IPTC)");
      if (data[at + 1] === 0xfe) found.push("comment");
    }
  } else {
    assert.equal(data.subarray(1, 4).toString(), "PNG", "assets must be PNG or JPEG");
    for (let at = 8; at + 8 <= data.length; at += 12 + data.readUInt32BE(at)) {
      const chunk = data.subarray(at + 4, at + 8).toString();
      if (["tEXt", "zTXt", "iTXt", "eXIf"].includes(chunk)) found.push(chunk);
    }
  }
  return found;
}

test("assets: each image is referenced, licensed, small, an exact copy and free of metadata", () => {
  const onDisk = readdirSync(join(BUNDLE, "assets")).map((name) => `assets/${name}`).sort();
  const referenced = bio.projects.map((p: any) => p.image).filter(Boolean).sort();
  assert.deepEqual(onDisk, referenced);
  assert.deepEqual(licences.map((r) => r.file).sort(), referenced);
  for (const row of licences) {
    const data = readFileSync(join(BUNDLE, row.file));
    assert.equal(row.licence, "Owner-authored", row.file);
    assert.ok(row.author && row.review, row.file);
    assert.equal(data.length, row.bytes, row.file);
    assert.ok(data.length <= 500 * 1024, `${row.file} is over 500 KB`);
    assert.equal(sha256(data), row.sha256, row.file);
    assert.deepEqual(metadata(data), [], row.file);
  }
});

test("assets: each image is an exact copy of its source", needsSource, () => {
  for (const row of licences) {
    const rel = /^sudeeparyan\.github\.io@[0-9a-f]+:(src\/.+)$/.exec(row.source)?.[1];
    assert.ok(rel, `${row.file}: source must be sudeeparyan.github.io@<commit>:src/...`);
    assert.ok(readFileSync(join(BUNDLE, row.file)).equals(readFileSync(join(CLONE, rel))), `${row.file} differs from ${row.source}`);
  }
});

test("extractor: two runs are byte-identical and equal the committed bundle", needsSource, (t) => {
  const runs = [1, 2].map(() => mkdtempSync(join(tmpdir(), "sdt-biography-")));
  try {
    for (const out of runs) {
      const run = spawnSync(process.execPath, [EXTRACTOR, "--out", out], { encoding: "utf8" });
      if (run.status === 3) return t.skip(`parser or source unavailable: ${run.stderr.trim()}`);
      assert.equal(run.status, 0, run.stderr);
    }
    const files = (root: string) => [
      "biography.json",
      "licences.json",
      ...(existsSync(join(root, "assets")) ? readdirSync(join(root, "assets")).sort().map((n) => `assets/${n}`) : []),
    ];
    // JSON is compared without CR, so a Windows autocrlf checkout of the committed copy still matches.
    const hash = (root: string, name: string) => sha256(name.endsWith(".json") ? text(join(root, name)) : readFileSync(join(root, name)));
    const [first, second] = runs;
    for (const name of ["biography.json", "licences.json"]) {
      assert.ok(readFileSync(join(first, name)).equals(readFileSync(join(second, name))), `${name} differs between runs`);
    }
    assert.deepEqual(files(first), files(second));
    assert.deepEqual(files(first), files(BUNDLE));
    for (const name of files(BUNDLE)) {
      assert.equal(hash(first, name), hash(second, name), `${name} differs between runs`);
      assert.equal(hash(first, name), hash(BUNDLE, name), `${name} is stale or hand-edited`);
    }
  } finally {
    for (const out of runs) rmSync(out, { recursive: true, force: true });
  }
});
