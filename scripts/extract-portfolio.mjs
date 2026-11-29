#!/usr/bin/env node
// SDT-DATA-002: turns a LOCAL clone of the owner's old portfolio (not vendored: it carries personal data,
// AGENTS.md R16) and the
// profile identity paragraph in VISION.md §4 into packages/world-data/biography/ (biography.json, assets/,
// licences.json). Brief: docs/plans/briefs/SDT-DATA-002.md.
//
//   node scripts/extract-portfolio.mjs               write the bundle
//   node scripts/extract-portfolio.mjs --check       exit 1 if the committed bundle differs from a fresh run
//   node scripts/extract-portfolio.mjs --out <dir>   write the bundle somewhere else (used by the test)
//
// Source: $SDT_PORTFOLIO_DIR, else example_code/core/portfolio-legacy (git-ignored). It must be a git clone
// of sudeeparyan.github.io at PORTFOLIO_COMMIT, so every run reads the same bytes.
//
// Parsing: the JSX is read with @babel/parser, pinned below and fetched into a temp folder, so the repo gets
// no new dependency. The npm lockfile integrity of that folder must equal PARSER_INTEGRITY. Set
// SDT_PARSER_DIR to use another folder. No source file is ever executed.
//
// Exit codes: 0 ok · 1 extraction, validation or --check failure · 2 bad arguments · 3 parser or source unavailable.
//
// This repository is PUBLIC (AGENTS.md R16). Anything doubtful is left out and printed under "left out".
// Never add a phone number, e-mail address or private repository name to this file.
import { execSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const PARSER_VERSION = "7.29.2";
const PARSER_INTEGRITY =
  "sha512-4GgRzy/+fsBa72/RZVJmGKPmZu9Byn8o4MoLpmNe1m8ZfYnz5emHLQz3U4gLud6Zwl0RZIcgiLD7Uq7ySFuDLA==";

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const PORTFOLIO_COMMIT = "87bc39ee5c0d";
const PORTFOLIO = resolve(process.env.SDT_PORTFOLIO_DIR || join(REPO, "example_code", "core", "portfolio-legacy"));
const SRC = join(PORTFOLIO, "src");
const BUNDLE = join(REPO, "packages", "world-data", "biography");

// ---- Reviewed decisions (change these, never the output by hand) ----------------------------------------

// The portfolio labels every project in this category "Data cannot be displayed due to confidentiality
// agreement", and its experience section says client project names and details are not disclosed.
const HOLD_BACK_CATEGORIES = new Set(["soliton"]);

// `project.repo` has no owner field, so it can only mean Sudeeparyan/<name>. A name is published only if it
// is on this list: repositories confirmed PUBLIC under that owner with `gh repo list` on 2026-11-29.
// Any other link (not public, not found, or another owner) becomes null.
const GITHUB_OWNER = "sudeeparyan";
const PUBLIC_REPOS = new Set(["ai_knowledge_base", "sudeepcart", "s-movies", "weatherapp.github.io", "planner_final"]);

// Images are copied only after a person or agent has looked at them: no personal data, and plausibly the
// owner's own work. Unlisted images are never copied, so images that failed review are simply not listed
// (this file is public and must not point at them).
const MAX_IMAGE_BYTES = 500 * 1024;
const NOT_OWN_WORK = "cannot be confirmed as wholly owner-authored (R19)";
const IMAGE_REVIEW = {
  "Images/Projects/AI-Academy/AI_KnowledgeBase.png": { ok: true, note: "UI screenshot; no personal data seen" },
  "Images/Projects/AI-Academy/AI_Notebook.png": { ok: true, note: "UI screenshot; only a reserved example.com placeholder account" },
  "Images/Projects/AI-Academy/AI_Solution_Builder_1.png": { ok: true, note: "UI screenshot; no personal data seen" },
  "Images/Projects/AI-Academy/AI_Finance4.png": { ok: true, note: "empty chat screen; no figures or accounts" },
  "Images/Projects/S-cart3.png": { ok: false, note: NOT_OWN_WORK },
  "Images/Projects/weather_app.jpg": { ok: false, note: NOT_OWN_WORK },
  "Images/Projects/rover.jpg": { ok: true, note: "photo of the rover hardware; no people; no EXIF" },
};
const IMAGE_AUTHOR = "G. Sudeep Aryan (owner)";
const IMAGE_LICENCE = "Owner-authored";

const ERA_BY_DEGREE = [
  [/^Master\b/, "msc"],
  [/^Bachelor\b/, "btech"],
  [/\bSecondary Education$/, "school"],
];

// Certificates carry no issuer field; the issuing platform is read from the credential link's host.
const ISSUER_BY_HOST = {
  "coursera.org": "Coursera",
  "www.edureka.co": "Edureka",
  "learn.microsoft.com": "Microsoft",
  "learn.deeplearning.ai": "DeepLearning.AI",
  "academy.langchain.com": "LangChain Academy",
};
const CERTIFICATE_ARRAYS = ["certificatesData", "aiCertificatesData"];
const UNMAPPED_ARRAYS = {
  publicationsData: "no publications field in the schema",
  awardsData: "no awards field in the schema",
  lorData: "names other people (R16)",
};

// Contact.jsx is an allowlist: only these two profile links are read. Nothing else leaves that file,
// apart from the city and country in the map link.
const PROFILE_LINK_HOSTS = { GitHub: "github.com", LinkedIn: "www.linkedin.com" };

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// ---- Parser ---------------------------------------------------------------------------------------------

function parserIsPinned(dir) {
  try {
    const lock = JSON.parse(readFileSync(join(dir, "package-lock.json"), "utf8"));
    const entry = lock.packages["node_modules/@babel/parser"];
    return entry.version === PARSER_VERSION && entry.integrity === PARSER_INTEGRITY;
  } catch {
    return false;
  }
}

function loadParser() {
  const dir = resolve(process.env.SDT_PARSER_DIR || join(tmpdir(), `sdt-babel-parser-${PARSER_VERSION}`));
  const entry = join(dir, "node_modules", "@babel", "parser", "lib", "index.js");
  if (!existsSync(entry) || !parserIsPinned(dir)) {
    mkdirSync(dir, { recursive: true });
    if (!existsSync(join(dir, "package.json"))) {
      writeFileSync(join(dir, "package.json"), '{ "name": "sdt-parser-cache", "private": true }\n');
    }
    try {
      // A shell is needed for npm.cmd on Windows. The command holds only constants; the folder is the cwd.
      execSync(`npm install @babel/parser@${PARSER_VERSION} --save-exact --ignore-scripts --no-audit --no-fund`, {
        cwd: dir,
        stdio: "pipe",
      });
    } catch (error) {
      throw Object.assign(new Error(`could not install @babel/parser@${PARSER_VERSION} into ${dir}: ${error.message}`), { exitCode: 3 });
    }
  }
  if (!existsSync(entry) || !parserIsPinned(dir)) {
    throw Object.assign(new Error(`@babel/parser in ${dir} does not match the pinned version and integrity`), { exitCode: 3 });
  }
  return createRequire(import.meta.url)(entry);
}

// ---- AST helpers ----------------------------------------------------------------------------------------

function* walk(node) {
  if (Array.isArray(node)) {
    for (const child of node) yield* walk(child);
    return;
  }
  if (!node || typeof node.type !== "string") return;
  yield node;
  for (const [key, value] of Object.entries(node)) {
    if (key === "loc" || key === "extra" || key === "comments" || key.endsWith("Comments")) continue;
    if (value && typeof value === "object") yield* walk(value);
  }
}

const isImport = (value) => Boolean(value) && typeof value === "object" && "importFrom" in value;

/** Reads a literal without running any code. Anything that is not plain data throws. */
function literal(node, bindings) {
  switch (node.type) {
    case "StringLiteral":
    case "NumericLiteral":
    case "BooleanLiteral":
      return node.value;
    case "NullLiteral":
      return null;
    case "TemplateLiteral":
      if (node.expressions.length === 0) return node.quasis[0].value.cooked;
      break;
    case "ArrayExpression":
      return node.elements.map((element) => literal(element, bindings));
    case "ObjectExpression":
      return Object.fromEntries(
        node.properties.map((property) => {
          if (property.type !== "ObjectProperty" || property.computed) throw new Error(`unsupported property at line ${property.loc.start.line}`);
          return [property.key.name ?? property.key.value, literal(property.value, bindings)];
        }),
      );
    case "Identifier":
      if (bindings.has(node.name)) return bindings.get(node.name);
      break;
  }
  throw new Error(`not a plain literal: ${node.type} at line ${node.loc.start.line}`);
}

function readSource(parser, name) {
  const file = join(SRC, name);
  const ast = parser.parse(readFileSync(file, "utf8"), { sourceType: "module", plugins: ["jsx"] });
  const bindings = new Map();
  for (const statement of ast.program.body) {
    if (statement.type === "ImportDeclaration") {
      for (const specifier of statement.specifiers) bindings.set(specifier.local.name, { importFrom: statement.source.value });
    } else if (statement.type === "VariableDeclaration") {
      for (const declaration of statement.declarations) {
        if (declaration.id.type === "Identifier" && declaration.init?.type === "StringLiteral") {
          bindings.set(declaration.id.name, declaration.init.value);
        }
      }
    }
  }
  return { file, name, ast, bindings };
}

/** The value of the one `const <variable> = <literal>` in a file. */
function constant(source, variable) {
  const found = [...walk(source.ast.program)].filter((n) => n.type === "VariableDeclarator" && n.id.name === variable);
  if (found.length !== 1) throw new Error(`${source.name}: expected one '${variable}', found ${found.length}`);
  return literal(found[0].init, source.bindings);
}

/** String attributes of every <tag ...> element in a file, in source order. */
function elements(source, tag) {
  return [...walk(source.ast.program)]
    .filter((n) => n.type === "JSXOpeningElement" && n.name.name === tag)
    .map((n) =>
      Object.fromEntries(
        n.attributes.filter((a) => a.type === "JSXAttribute" && a.value?.type === "StringLiteral").map((a) => [a.name.name, a.value.value]),
      ),
    );
}

// ---- Value helpers --------------------------------------------------------------------------------------

const slug = (text) => text.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

function must(value, what) {
  if (value === undefined || value === null || value === "") throw new Error(`missing ${what}`);
  return value;
}

function monthYear(month, year) {
  const index = MONTHS.indexOf(month);
  if (index < 0) throw new Error(`unknown month '${month}'`);
  return `${year}-${String(index + 1).padStart(2, "0")}`;
}

function period(text) {
  const match = /^([A-Z][a-z]{2}) (\d{4}) - (?:Present|([A-Z][a-z]{2}) (\d{4}))$/.exec(text);
  if (!match) throw new Error(`unknown period format '${text}'`);
  return { start: monthYear(match[1], match[2]), end: match[3] ? monthYear(match[3], match[4]) : null };
}

/** True for links that cannot be published; returns the reason, or null when the link is fine. */
function badLink(url) {
  if (!/^https:\/\/\S+$/.test(url)) return "not an https link";
  const video = /youtube\.com\/watch\?v=([^&]*)/.exec(url);
  if (video && !/^[A-Za-z0-9_-]{11}$/.test(video[1])) return "placeholder YouTube link (not a video id)";
  if (/\d{10,}/.test(url)) return "contains a long account-like number";
  return null;
}

// ---- Sections -------------------------------------------------------------------------------------------

function extractPerson(parser) {
  const vision = readFileSync(join(REPO, "VISION.md"), "utf8");
  const match = /^### Profile Identity\s*\r?\n\*\*(.+?)\*\* — (.+?)\s*$/m.exec(vision);
  if (!match) throw new Error("VISION.md: 'Profile Identity' paragraph not found");
  const [, name, summary] = match;
  const headline = summary.split(" specializing in ")[0];

  const contact = readSource(parser, "components/Contact.jsx");
  const links = elements(contact, "a")
    .filter((a) => Object.hasOwn(PROFILE_LINK_HOSTS, a["aria-label"]))
    .map((a) => {
      const label = a["aria-label"];
      if (new URL(a.href).hostname !== PROFILE_LINK_HOSTS[label]) throw new Error(`unexpected host for the ${label} link`);
      return { label, url: a.href };
    });
  if (links.length !== Object.keys(PROFILE_LINK_HOSTS).length) throw new Error("expected one GitHub and one LinkedIn link");

  const map = elements(contact, "iframe").find((f) => f.title === "Location Map");
  const place = decodeURIComponent(/!2s([^!]+)!/.exec(must(map?.src, "map link"))?.[1] ?? "");
  const location = /^[\p{L} .'-]+, [\p{L} .'-]+$/u.test(place) ? place : null;

  return { name, headline, summary, location, links };
}

function extractEducation(parser) {
  return elements(readSource(parser, "components/Education.jsx"), "EducationItem").map((item) => {
    const years = /^(\d{4}) - (\d{4})$/.exec(must(item.years, "education years"));
    if (!years) throw new Error(`unknown years format '${item.years}'`);
    const era = ERA_BY_DEGREE.find(([pattern]) => pattern.test(item.degree))?.[1];
    if (!era) throw new Error(`no era for degree '${item.degree}'`);
    const [degree, field = null] = item.degree.split(/ in (.+)/);
    const comma = item.institute.lastIndexOf(", ");
    const institution = comma < 0 ? item.institute : item.institute.slice(0, comma);
    const grade = (item.grade ?? "").trim();
    return {
      id: slug(institution),
      institution,
      degree,
      field,
      start: years[1],
      end: years[2],
      location: comma < 0 ? null : item.institute.slice(comma + 2),
      era,
      // An empty grade ("Grade : ") is a blank in the source, not a highlight.
      highlights: grade && !grade.endsWith(":") ? [grade] : [],
    };
  });
}

function extractExperience(parser) {
  const cards = constant(readSource(parser, "components/Experience.jsx"), "experiences");
  return cards.map((card) => ({
    id: slug(card.caption),
    organisation: card.caption,
    role: card.title,
    ...period(card.period),
    location: null,
    // Card line, then each role block's title followed by its section titles. Most section descriptions
    // exceed the 300-character highlight limit, so none are carried and no text is cut or split.
    highlights: [
      ...(card.description ? [card.description] : []),
      ...card.details.flatMap((block) => [block.title, ...block.sections.map((section) => section.title)]),
    ],
    skills: [], // the portfolio has no per-job skill list
  }));
}

function extractProjects(parser, notes) {
  const source = readSource(parser, "components/Projects.jsx");
  const byCategory = constant(source, "projectsByCategory");
  const raws = Object.values(byCategory).flat();
  const images = [];
  const projects = [];

  // Held-back titles are counted, never printed: some name clients, and this output gets pasted into reports.
  for (const category of HOLD_BACK_CATEGORIES) {
    const count = raws.filter((raw) => raw.category === category).length;
    notes.push(`${count} projects held back: category '${category}' is marked confidential in the portfolio`);
  }

  raws.forEach((raw, index) => {
    if (HOLD_BACK_CATEGORIES.has(raw.category)) return;
    const title = must(raw.name, "project name").trim();
    const id = slug(title);
    const note = (text) => notes.push(`project "${title}": ${text}`);
    // A value copied word for word from an earlier project is a template left-over, not a fact about this one.
    const copied = (value) => raws.slice(0, index).some((earlier) => Object.values(earlier).includes(value));

    let summary = must(raw.objective, `objective of ${title}`).trim();
    if (copied(raw.objective)) {
      summary = must(raw.projectDetails?.challenge, `challenge of ${title}`).trim();
      note("objective repeats an earlier project, so summary is projectDetails.challenge");
    }

    // The portfolio splits this string on commas; the full stop that ends two of the lists is not part of a tool.
    let tech = (raw.tools ?? "").trim().replace(/\.$/, "").split(",").map((t) => t.trim()).filter(Boolean);
    if (raw.tools && copied(raw.tools)) {
      tech = [];
      note("tools list repeats an earlier project, so tech is empty");
    }

    let url = raw.liveLink ?? null;
    const linkProblem = url && (copied(url) ? "repeats an earlier project's link" : badLink(url));
    if (linkProblem) {
      url = null;
      note(`live link dropped: ${linkProblem}`);
    }

    let repo = null;
    const parts = /^https:\/\/github\.com\/([^/]+)\/([^/?#]+?)\/?$/.exec(raw.repoLink ?? "");
    if (parts && parts[1].toLowerCase() === GITHUB_OWNER && PUBLIC_REPOS.has(parts[2].toLowerCase())) {
      repo = parts[2];
    } else if (raw.repoLink) {
      note(parts && parts[1].toLowerCase() !== GITHUB_OWNER
        ? "repo is null: it belongs to another GitHub owner, which the schema cannot express"
        : "repo is null: the linked repository is not on the verified public list");
    }

    // The first screenshot, in the component's own order, that was reviewed and is small enough.
    let image = null;
    const candidates = (raw.images ?? [raw.image]).filter(isImport);
    for (const candidate of candidates) {
      const file = resolve(dirname(source.file), candidate.importFrom);
      const key = relative(SRC, file).split(sep).join("/");
      const review = IMAGE_REVIEW[key];
      if (!review?.ok) {
        note(`image not copied: ${key} (${review ? review.note : "not reviewed"})`);
        continue;
      }
      const bytes = readFileSync(file);
      if (bytes.length > MAX_IMAGE_BYTES) {
        note(`image not copied: ${key} (${bytes.length} bytes is over the ${MAX_IMAGE_BYTES} byte limit)`);
        continue;
      }
      image = `assets/${id}${extname(file).toLowerCase()}`;
      images.push({
        bytes,
        row: {
          file: image,
          source: `sudeeparyan.github.io@${PORTFOLIO_COMMIT}:src/${key}`,
          author: IMAGE_AUTHOR,
          licence: IMAGE_LICENCE,
          sha256: sha256(bytes),
          bytes: bytes.length,
          review: review.note,
        },
      });
      break;
    }
    if (!image) note(candidates.length ? "image is null" : "image is null: the portfolio shows only a placeholder");

    projects.push({ id, title, summary, tech, repo, url, image });
  });

  return { projects, images };
}

function extractSkillGroups(parser) {
  return constant(readSource(parser, "components/Skills.jsx"), "skillCategories").map((category) => ({
    group: category.title,
    items: category.skills.map((skill) => skill.trim()),
  }));
}

function extractCertifications(parser, notes) {
  // The lists live in dashboard.jsx, which renders them; components/Certifications.jsx holds no data.
  const source = readSource(parser, "dashboard.jsx");
  const items = CERTIFICATE_ARRAYS.flatMap((name) => constant(source, name));
  for (const [name, reason] of Object.entries(UNMAPPED_ARRAYS)) {
    notes.push(`${name}: ${constant(source, name).length} entries left out (${reason})`);
  }
  return items.map((item) => {
    const host = new URL(item.href).hostname;
    const issuer = ISSUER_BY_HOST[host];
    if (!issuer) throw new Error(`no issuer known for certificate host ${host}`);
    let url = item.href;
    const problem = items.filter((other) => other.href === item.href).length > 1
      ? "the same link is used for two different certificates"
      : badLink(item.href);
    if (problem) {
      url = null;
      notes.push(`certificate "${item.title}": link dropped (${problem})`);
    }
    return { id: slug(item.title), name: item.title, issuer, date: null, url };
  });
}

// ---- Output ---------------------------------------------------------------------------------------------

const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const toJson = (value) => `${JSON.stringify(value, null, 2)}\n`;

async function validate(biography) {
  const generated = join(REPO, "packages", "world-data", "generated", "ts", "index.ts");
  const { biographySchema } = await import(pathToFileURL(generated).href);
  const result = biographySchema.safeParse(biography);
  if (!result.success) {
    const issues = result.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("\n  ");
    throw new Error(`biography does not match the schema:\n  ${issues}`);
  }
  for (const list of [biography.education, biography.experience, biography.projects, biography.certifications]) {
    if (new Set(list.map((entry) => entry.id)).size !== list.length) throw new Error("duplicate id in a section");
  }
}

function parseArgs(argv) {
  if (argv.length === 0) return { check: false, out: BUNDLE };
  if (argv.length === 1 && argv[0] === "--check") return { check: true, out: BUNDLE };
  if (argv.length === 2 && argv[0] === "--out") return { check: false, out: resolve(argv[1]) };
  throw Object.assign(new Error("usage: extract-portfolio.mjs [--check | --out <dir>]"), { exitCode: 2 });
}

function requireSource() {
  let head = "";
  try {
    head = execSync("git rev-parse HEAD", { cwd: PORTFOLIO, stdio: "pipe" }).toString().trim();
  } catch {
    throw Object.assign(new Error(`no portfolio clone at ${PORTFOLIO} (set SDT_PORTFOLIO_DIR)`), { exitCode: 3 });
  }
  if (!head.startsWith(PORTFOLIO_COMMIT)) {
    throw Object.assign(new Error(`portfolio clone is at ${head.slice(0, 12)}, expected ${PORTFOLIO_COMMIT}`), { exitCode: 3 });
  }
}

async function main() {
  const { check, out } = parseArgs(process.argv.slice(2));
  requireSource();
  const parser = loadParser();
  const notes = [];
  const person = extractPerson(parser);
  const education = extractEducation(parser);
  const experience = extractExperience(parser);
  const { projects, images } = extractProjects(parser, notes);
  const skill_groups = extractSkillGroups(parser);
  const certifications = extractCertifications(parser, notes);

  const biography = { schema: "sdt.biography/1", person, education, experience, projects, skill_groups, certifications };
  await validate(biography);

  const rows = images.map((i) => i.row).sort((a, b) => (a.file < b.file ? -1 : 1));
  const files = new Map([
    ["biography.json", Buffer.from(toJson(biography))],
    ["licences.json", Buffer.from(toJson(rows))],
    ...images.map((i) => [i.row.file, i.bytes]),
  ]);

  // Text files are compared without CR, so a Windows autocrlf checkout does not count as a change.
  const same = (name, data) => {
    const target = join(out, name);
    if (!existsSync(target)) return false;
    const current = readFileSync(target);
    return name.endsWith(".json") ? current.toString("utf8").replace(/\r\n/g, "\n") === data.toString("utf8") : current.equals(data);
  };

  const changed = [...files.keys()].filter((name) => !same(name, files.get(name)));
  const assetDir = join(out, "assets");
  const strays = existsSync(assetDir) ? readdirSync(assetDir).filter((f) => !files.has(`assets/${f}`)) : [];

  if (!check) {
    mkdirSync(assetDir, { recursive: true });
    for (const name of changed) writeFileSync(join(out, name), files.get(name));
  }

  console.log(`parser: @babel/parser ${PARSER_VERSION} (lockfile integrity matches the pin)`);
  console.log(
    `counts: education ${education.length}, experience ${experience.length}, projects ${projects.length}, ` +
      `certifications ${certifications.length}, skill groups ${skill_groups.length}, ` +
      `skills ${skill_groups.reduce((n, g) => n + g.items.length, 0)}, images ${images.length}`,
  );
  console.log(`image bytes: ${rows.reduce((n, r) => n + r.bytes, 0)}`);
  console.log(`left out or changed (${notes.length}):`);
  for (const line of notes) console.log(`  - ${line}`);
  console.log(`sha256 biography.json ${sha256(files.get("biography.json"))}`);
  console.log(`sha256 licences.json  ${sha256(files.get("licences.json"))}`);
  // Nothing is deleted here (AGENTS.md R12): stray assets are reported, and the test fails on them.
  if (strays.length) console.log(`stray files in assets/: ${strays.join(", ")}`);
  if (check) {
    if (changed.length || strays.length) throw new Error(`--check failed; differs: ${[...changed, ...strays].join(", ")}`);
    console.log(`check: ${files.size} files match a fresh extraction`);
  } else {
    console.log(`wrote ${changed.length} of ${files.size} files (the rest were already identical)`);
  }
}

main().catch((error) => {
  console.error(`extract-portfolio: ${error.message}`);
  process.exitCode = error.exitCode ?? 1;
});
