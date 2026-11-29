#!/usr/bin/env node
/**
 * Privacy scan v0 (SDT-QA-001; AGENTS.md R16 and R21; docs/plans/05 section 3).
 *
 * A build that would leak private data must fail. This scans a folder (default apps/world/dist/, or any paths given)
 * for: canary tokens, private paths, local absolute paths, emails, phone numbers, API-key shapes and PEM headers.
 *
 *   node scripts/privacy-scan.mjs [options] [path ...]
 *     --canaries <file>   canary list   (default scripts/privacy-canaries.json)
 *     --allowlist <file>  known-public strings (default scripts/privacy-allowlist.json)
 *
 * Exit 0: clean, or nothing to scan (default folder not built yet).  Exit 1: findings, listed as `file:line: rule`.
 * Exit 2: bad usage or bad config (a gate that cannot load its rules must not pass silently).
 * A matched value is never printed in full: at most its first 4 characters. Node 24, standard library only.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const DEFAULT_TARGET = 'apps/world/dist';
const DEFAULT_CANARIES = path.join(SCRIPT_DIR, 'privacy-canaries.json');
const DEFAULT_ALLOWLIST = path.join(SCRIPT_DIR, 'privacy-allowlist.json');

const MAX_BYTES = 200 * 1024 * 1024; // a bigger file is a finding, never silently skipped
const MAX_LISTED = 200;

// Full rules (including emails and phones) run on these. Everything else is treated as binary: canaries, private
// paths, local paths, key shapes and PEM headers only, because random bytes would trip the email and phone shapes.
const TEXT_EXT = new Set([
  '.js', '.mjs', '.cjs', '.css', '.html', '.htm', '.json', '.map', '.txt', '.svg', '.xml', '.webmanifest', '.gltf',
  '.md', '.yml', '.yaml', '.csv', '.ts', '.tsx', '.jsx', '.mts', '.cts',
]);

// "logo@2x.png" is not an email: skip matches whose last label is a file extension.
const ASSET_TLDS = new Set([
  'png', 'jpg', 'jpeg', 'gif', 'webp', 'avif', 'svg', 'ico', 'bmp', 'tif', 'tiff', 'ktx', 'ktx2', 'basis', 'glb',
  'gltf', 'bin', 'hdr', 'exr', 'woff', 'woff2', 'ttf', 'otf', 'eot', 'css', 'js', 'mjs', 'cjs', 'ts', 'tsx', 'jsx',
  'map', 'json', 'html', 'htm', 'txt', 'wasm', 'mp3', 'mp4', 'ogg', 'wav', 'webm',
]);

const digitCount = (s) => s.replace(/\D/g, '').length;

// Rules that run on text and on binary content.
const COMMON_RULES = [
  { rule: 'private-path/private_vault', re: /private_vault/gi },
  { rule: 'private-path/private_inputs', re: /private_inputs/gi },
  { rule: 'private-path/example_code', re: /example_code/gi },
  { rule: 'private-path/00-inbox', re: /00-inbox/gi },
  { rule: 'private-path/daily', re: /[\\/]daily[\\/]/gi },
  { rule: 'private-path/people', re: /[\\/]people[\\/]/gi },
  { rule: 'private-path/_desks', re: /_desks[\\/]/gi },
  { rule: 'private-path/_backup', re: /_backup[\\/]/gi },
  // C:\Users\..., file:///C:/Users/... (also JSON/JS-escaped backslashes) and /Users/<name>/Desktop, /home/<name>/.ssh ...
  { rule: 'local-path/windows', re: /(?<![A-Za-z0-9])[A-Za-z]:(?:\\{1,4}|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\{1,4}|\/)/gi },
  { rule: 'local-path/unix', re: /\/(?:Users|home)\/[A-Za-z0-9._-]{1,64}\/(?:Desktop|Documents|Downloads|\.ssh|\.config|\.claude|\.aws)(?![A-Za-z0-9_-])/g },
  // Key shapes. Plain `sk-` words (CSS class names) are skipped: a real key body has a digit or a capital letter.
  { rule: 'api-key/sk', re: /(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}/g, check: (v) => /[0-9A-Z]/.test(v.slice(3)) },
  { rule: 'api-key/aws', re: /(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])/g },
  { rule: 'api-key/google', re: /(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/g },
  { rule: 'api-key/github', re: /(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,255}/g },
  { rule: 'api-key/github', re: /(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,255}/g },
  { rule: 'api-key/slack', re: /(?<![A-Za-z0-9])xox[abeoprs]-[A-Za-z0-9-]{10,}/g },
  { rule: 'api-key/huggingface', re: /(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{34,}/g },
  { rule: 'pem-header', re: /-----BEGIN [A-Z0-9 ]{1,40}-----/g },
];

// Rules that only make sense on text.
const TEXT_RULES = [
  {
    rule: 'email',
    re: /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/g,
    check: (v) => !ASSET_TLDS.has(v.slice(v.lastIndexOf('.') + 1).toLowerCase()),
  },
  // +353 87 123 4567, +1 (555) 123-4567, +353871234567. "+" must not follow a word character (base64, "1e+100").
  {
    rule: 'phone',
    re: /(?<![\w+/=.-])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,6}\)?){1,5}(?!\d)/g,
    check: (v) => digitCount(v) >= 9, // no upper limit: a number followed by "2026" must still be caught
  },
  // (555) 123-4567, 555-123-4567
  { rule: 'phone', re: /(?<![\w-])(?<!\d\.)\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-]|\.\d)/g },
  // 087 123 4567, 01 234 5678, 07700 900123
  {
    rule: 'phone',
    re: /(?<![\w+/=.-])0[1-9]\d{0,3}[ -]\d{3}[ -]?\d{3,4}(?![\d-]|\.\d)/g,
    check: (v) => digitCount(v) >= 9,
  },
];

// Findings about a file as a whole: it could not be checked, so it fails.
const WHOLE_FILE_RULES = new Set(['file-too-large', 'glb-malformed', 'symlink']);

// Rules that may be allowlisted. Canaries, key shapes and PEM headers never can: they are always a leak.
const ALLOWABLE = new Set(['email', 'phone', 'private-path', 'local-path']);

class ConfigError extends Error {}

// ---------------------------------------------------------------------------------------------------------------
// Config

function readJson(file, what) {
  let raw;
  try {
    raw = fs.readFileSync(file, 'utf8');
  } catch (err) {
    throw new ConfigError(`cannot read ${what} file ${file}: ${err.code ?? err.message}`);
  }
  try {
    return JSON.parse(raw);
  } catch {
    throw new ConfigError(`${what} file ${file} is not valid JSON`);
  }
}

/** A canary is found as plain text or as base64 / base64url (at any of the 3 byte alignments). */
function base64Needles(token) {
  const out = new Set();
  for (let pad = 0; pad < 3; pad++) {
    const enc = Buffer.concat([Buffer.alloc(pad), Buffer.from(token)]).toString('base64').replace(/=+$/, '');
    const head = [0, 2, 3][pad]; // leading chars that still depend on the pad bytes
    const tail = (pad + token.length) % 3 === 0 ? 0 : 1; // last char of a partial group depends on the next byte
    const core = enc.slice(head, enc.length - tail);
    out.add(core);
    out.add(core.replace(/\+/g, '-').replace(/\//g, '_'));
  }
  return [...out];
}

export function loadCanaries(file) {
  const doc = readJson(file, 'canaries');
  if (doc?.schema !== 'sdt.privacy-canaries/1' || !Array.isArray(doc.canaries) || doc.canaries.length === 0) {
    throw new ConfigError(`canaries file ${file} must have schema "sdt.privacy-canaries/1" and a non-empty "canaries" list`);
  }
  const ids = new Set();
  const tokens = new Set();
  const needles = [];
  for (const c of doc.canaries) {
    if (typeof c?.id !== 'string' || !/^[a-z0-9][a-z0-9-]{1,40}$/.test(c.id)) {
      throw new ConfigError(`canaries file ${file}: every canary needs an "id" like "vault-note"`);
    }
    // Only obviously fake, generated tokens: this keeps real data out of a public file.
    if (typeof c.token !== 'string' || !/^SDT-CANARY-[0-9a-f]{16,64}$/.test(c.token)) {
      throw new ConfigError(`canaries file ${file}: canary "${c.id}" must be SDT-CANARY- followed by 16 to 64 lowercase hex characters`);
    }
    if (ids.has(c.id) || tokens.has(c.token)) throw new ConfigError(`canaries file ${file}: duplicate canary "${c.id}"`);
    ids.add(c.id);
    tokens.add(c.token);
    for (const needle of [c.token, ...base64Needles(c.token)]) needles.push({ rule: `canary/${c.id}`, needle });
  }
  return needles;
}

export function loadAllowlist(file) {
  if (!fs.existsSync(file)) throw new ConfigError(`allowlist file ${file} not found (an empty "entries" list is fine)`);
  const doc = readJson(file, 'allowlist');
  if (doc?.schema !== 'sdt.privacy-allowlist/1' || !Array.isArray(doc.entries)) {
    throw new ConfigError(`allowlist file ${file} must have schema "sdt.privacy-allowlist/1" and an "entries" list`);
  }
  return doc.entries.map((e, i) => {
    const where = `allowlist file ${file}, entry ${i}`;
    if (!ALLOWABLE.has(e?.rule)) {
      throw new ConfigError(`${where}: "rule" must be one of ${[...ALLOWABLE].join(', ')} (canaries, key shapes and PEM headers can never be allowlisted)`);
    }
    if (typeof e.value !== 'string' || e.value.length === 0) throw new ConfigError(`${where}: "value" must be the exact string to allow`);
    if (typeof e.reason !== 'string' || e.reason.trim().length < 10) throw new ConfigError(`${where}: "reason" must say why this string is public`);
    if (e.path != null && typeof e.path !== 'string') throw new ConfigError(`${where}: "path" must be a repo-relative file, a folder ending in "/", or null`);
    return { rule: e.rule, value: e.value.toLowerCase(), path: e.path ?? null };
  });
}

// ---------------------------------------------------------------------------------------------------------------
// Scanning

const family = (rule) => rule.split('/')[0];
const posix = (p) => p.split(path.sep).join('/');

function mask(value) {
  const n = Math.min(4, Math.floor(value.length / 2));
  return `"${value.slice(0, n)}..."`;
}

function unescapeJsonish(text) {
  return text
    .replace(/\\u([0-9a-fA-F]{4})/g, (m, h) => {
      const c = parseInt(h, 16);
      return c >= 0x20 && c !== 0x2028 && c !== 0x2029 ? String.fromCharCode(c) : m;
    })
    .replace(/\\([\\/])/g, '$1'); // newline count never changes, so line numbers stay right
}

/** Matches in a string: [{ rule, value, line, col }]. `text` false means binary (latin1) content. */
export function matchContent(content, { text, canaries }) {
  const found = [];
  const seen = new Set();
  const run = (str, escapedPass) => {
    const locate = makeLocator(str);
    const add = (rule, value, index) => {
      const { line, col } = locate(index);
      // One finding per rule, line and value (a minified bundle is one line). The first pass remembers the unescaped
      // form of each value, so the second pass skips only repeats: a different value on the same line is still reported.
      const key = `${rule}|${line}|${value}`;
      if (seen.has(key)) return;
      seen.add(key);
      if (!escapedPass) seen.add(`${rule}|${line}|${unescapeJsonish(value)}`);
      found.push({ rule, value, line, col });
    };
    for (const { rule, needle } of canaries) {
      for (let i = str.indexOf(needle); i !== -1; i = str.indexOf(needle, i + needle.length)) add(rule, needle, i);
    }
    for (const r of text ? [...COMMON_RULES, ...TEXT_RULES] : COMMON_RULES) {
      for (const m of str.matchAll(r.re)) {
        if (!r.check || r.check(m[0])) add(r.rule, m[0], m.index);
      }
    }
  };
  run(content, false);
  // Escaped forms in JSON and JS strings: a slash written as backslash-slash, a letter written as backslash-u-hex.
  if (text && /\\[\\/u]/.test(content)) run(unescapeJsonish(content), true);
  return found;
}

function makeLocator(text) {
  let starts = null;
  return (index) => {
    if (!starts) {
      starts = [0];
      for (let i = text.indexOf('\n'); i !== -1; i = text.indexOf('\n', i + 1)) starts.push(i + 1);
    }
    let lo = 0;
    let hi = starts.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (starts[mid] <= index) lo = mid;
      else hi = mid - 1;
    }
    return { line: lo + 1, col: index - starts[lo] + 1 };
  };
}

function decodeText(buf) {
  if (buf.length >= 2 && buf[0] === 0xff && buf[1] === 0xfe) return buf.toString('utf16le', 2); // PowerShell `>` files
  if (buf.length >= 2 && buf[0] === 0xfe && buf[1] === 0xff) return Buffer.from(buf.subarray(2)).swap16().toString('utf16le');
  return buf.toString('utf8');
}

/** The JSON chunk of a binary glTF (.glb), or null when the container is malformed. */
function glbJsonChunk(buf) {
  if (buf.length < 20 || buf.readUInt32LE(0) !== 0x46546c67) return null;
  let off = 12;
  while (off + 8 <= buf.length) {
    const len = buf.readUInt32LE(off);
    const type = buf.readUInt32LE(off + 4);
    const end = off + 8 + len;
    if (end > buf.length) return null;
    if (type === 0x4e4f534a) return buf.toString('utf8', off + 8, end);
    off = end;
  }
  return null;
}

/** Scan one file. Returns findings: [{ file, line, col, rule, value }] (value is for allowlisting only, never printed). */
export function scanFile(abs, relInRoot, canaries) {
  // The file name itself is part of the build: dist/people/x.json leaks even if the content is clean. Line 0 = name.
  const inName = matchContent(`/${posix(relInRoot)}`, { text: false, canaries });
  // A canary or key in a name must not be printed in full as part of the reported path.
  let display = displayPath(abs);
  for (const f of inName) {
    if (family(f.rule) === 'canary' || family(f.rule) === 'api-key') display = display.replaceAll(f.value, `${f.value.slice(0, 4)}...`);
  }

  const out = [];
  const seen = new Set(); // a .glb is read twice (JSON chunk, then raw bytes)
  const push = (rule, value, line, col) => {
    const key = `${rule}|${line}|${value}`;
    if (seen.has(key)) return;
    seen.add(key);
    out.push({ file: display, abs, line, col, rule, value });
  };
  for (const f of inName) push(f.rule, f.value, 0, 0);

  const size = fs.statSync(abs).size;
  if (size > MAX_BYTES) {
    push('file-too-large', `${size} bytes`, 0, 0);
    return out;
  }
  const buf = fs.readFileSync(abs);
  const ext = path.extname(abs).toLowerCase();

  const scanText = (content, text) => {
    for (const f of matchContent(content, { text, canaries })) push(f.rule, f.value, f.line, f.col);
  };

  if (ext === '.glb') {
    const json = glbJsonChunk(buf);
    if (json === null) push('glb-malformed', 'glb', 0, 0);
    else scanText(json, true);
    scanText(buf.toString('latin1'), false); // BIN chunk and embedded images: canaries, paths and key shapes
  } else if (TEXT_EXT.has(ext)) {
    scanText(decodeText(buf), true);
  } else {
    scanText(buf.toString('latin1'), false);
  }
  return out;
}

function displayPath(abs) {
  const rel = path.relative(process.cwd(), abs);
  return posix(rel === '' || rel.startsWith('..') || path.isAbsolute(rel) ? abs : rel);
}

function repoRelative(abs) {
  const rel = path.relative(REPO_ROOT, abs);
  return rel.startsWith('..') || path.isAbsolute(rel) ? posix(abs) : posix(rel);
}

function* walk(dir) {
  const entries = fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  for (const e of entries) {
    if (e.name === '.git') continue;
    const abs = path.join(dir, e.name);
    if (e.isSymbolicLink()) yield { abs, link: true }; // never followed, but reported: a deploy might follow it
    else if (e.isDirectory()) yield* walk(abs);
    else if (e.isFile()) yield { abs, link: false };
  }
}

function isAllowed(finding, allowlist) {
  if (!ALLOWABLE.has(family(finding.rule))) return false;
  const rel = repoRelative(finding.abs);
  const value = finding.value.toLowerCase();
  return allowlist.some(
    (a) => a.rule === family(finding.rule) && a.value === value && (a.path === null || rel === a.path || (a.path.endsWith('/') && rel.startsWith(a.path))),
  );
}

// ---------------------------------------------------------------------------------------------------------------
// CLI

function parseArgs(argv) {
  const opts = { canaries: DEFAULT_CANARIES, allowlist: DEFAULT_ALLOWLIST, paths: [], help: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--') {
      opts.paths.push(...argv.slice(i + 1));
      break;
    } else if (a === '-h' || a === '--help') {
      opts.help = true;
    } else if (a === '--canaries' || a === '--allowlist') {
      const v = argv[++i];
      if (!v) throw new ConfigError(`${a} needs a file path`);
      opts[a.slice(2)] = path.resolve(v);
    } else if (a.startsWith('-')) {
      throw new ConfigError(`unknown option ${a}`);
    } else {
      opts.paths.push(a);
    }
  }
  return opts;
}

const USAGE = `usage: node scripts/privacy-scan.mjs [--canaries <file>] [--allowlist <file>] [path ...]
  Scans paths (default ${DEFAULT_TARGET}/) for canaries, private paths, emails, phones, key shapes and PEM headers.
  Exit 0 clean (or nothing to scan), 1 findings (file:line: rule), 2 bad usage or config.`;

export function main(argv, log = console.log) {
  let opts;
  let canaries;
  let allowlist;
  try {
    opts = parseArgs(argv);
    if (opts.help) {
      log(USAGE);
      return 0;
    }
    // Load the rules first: a broken canary or allowlist file must fail CI even before there is a build to scan.
    canaries = loadCanaries(opts.canaries);
    allowlist = loadAllowlist(opts.allowlist);
  } catch (err) {
    if (!(err instanceof ConfigError)) throw err;
    console.error(`privacy-scan: ${err.message}`);
    return 2;
  }

  const targets = opts.paths.length > 0 ? opts.paths.map((p) => path.resolve(p)) : [path.join(REPO_ROOT, DEFAULT_TARGET)];
  if (opts.paths.length === 0 && !fs.existsSync(targets[0])) {
    log(`privacy-scan: nothing to scan, ${DEFAULT_TARGET}/ does not exist yet (no build). Config loaded: ${canaries.length} canary needles, ${allowlist.length} allowlist entries.`);
    return 0;
  }

  const findings = [];
  let allowed = 0;
  let files = 0;
  for (const target of targets) {
    let stat;
    try {
      stat = fs.statSync(target);
    } catch {
      console.error(`privacy-scan: path not found: ${displayPath(target)}`);
      return 2;
    }
    const list = stat.isDirectory() ? [...walk(target)] : [{ abs: target, link: false }];
    for (const { abs, link } of list) {
      if (link) {
        findings.push({ file: displayPath(abs), abs, line: 0, col: 0, rule: 'symlink', value: '' });
        continue;
      }
      files++;
      const rel = stat.isDirectory() ? path.relative(target, abs) : path.basename(abs);
      for (const f of scanFile(abs, rel, canaries)) {
        if (isAllowed(f, allowlist)) allowed++;
        else findings.push(f);
      }
    }
  }

  const where = targets.map(displayPath).join(', ');
  if (findings.length === 0) {
    log(`privacy-scan: PASS, ${files} file(s) scanned in ${where}, 0 findings, ${allowed} allowlisted.`);
    return 0;
  }
  findings.sort((a, b) => (a.file < b.file ? -1 : a.file > b.file ? 1 : a.line - b.line || a.col - b.col));
  for (const f of findings.slice(0, MAX_LISTED)) {
    const wholeFile = WHOLE_FILE_RULES.has(f.rule); // nothing was matched, so there is no value to preview
    const note = f.line > 0 ? ` (col ${f.col})` : wholeFile ? '' : ' (file name)';
    log(`${f.file}:${f.line}: ${f.rule}${note}${wholeFile ? '' : ` ${mask(f.value)}`}`);
  }
  if (findings.length > MAX_LISTED) log(`... and ${findings.length - MAX_LISTED} more`);
  const nFiles = new Set(findings.map((f) => f.file)).size;
  log(`privacy-scan: FAIL, ${findings.length} finding(s) in ${nFiles} file(s) of ${files} scanned in ${where} (${allowed} allowlisted). Do not publish this build (AGENTS.md R16).`);
  return 1;
}

const invokedDirectly = process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
if (invokedDirectly) process.exitCode = main(process.argv.slice(2));
