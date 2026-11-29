// Tests for scripts/privacy-scan.mjs (SDT-QA-001; AGENTS.md R16, R21).
// Run: node --test packages/world-data/tests/
//
// Every planted leak is built in a temp folder at test time, from string pieces where the value is key-shaped: the
// repo's pre-commit hook refuses staged lines that look like credentials, and this file must never hold one.
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..', '..', '..');
const SCRIPT = path.join(REPO, 'scripts', 'privacy-scan.mjs');
const REAL_CANARIES = path.join(REPO, 'scripts', 'privacy-canaries.json');
const CANARIES = JSON.parse(fs.readFileSync(REAL_CANARIES, 'utf8')).canaries;

const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'sdt-privacy-scan-'));
after(() => fs.rmSync(TMP, { recursive: true, force: true }));

let counter = 0;
const fresh = (label) => {
  const dir = path.join(TMP, `${label}-${counter++}`);
  fs.mkdirSync(dir, { recursive: true });
  return dir;
};

/** Create a folder holding { 'rel/path': string | Buffer } and return it. */
function tree(files, label = 'tree') {
  const dir = fresh(label);
  for (const [rel, content] of Object.entries(files)) {
    const abs = path.join(dir, rel);
    fs.mkdirSync(path.dirname(abs), { recursive: true });
    fs.writeFileSync(abs, content);
  }
  return dir;
}

function jsonFile(name, value) {
  const file = path.join(fresh('cfg'), name);
  fs.writeFileSync(file, JSON.stringify(value));
  return file;
}

const NO_ALLOW = jsonFile('allow.json', { schema: 'sdt.privacy-allowlist/1', entries: [] });

function scan(args, { cwd = REPO, allowlist = NO_ALLOW } = {}) {
  const full = allowlist ? ['--allowlist', allowlist, ...args] : args;
  const r = spawnSync(process.execPath, [SCRIPT, ...full], { encoding: 'utf8', cwd });
  return { code: r.status, out: r.stdout, err: r.stderr };
}

const findingLines = (out) => out.split('\n').filter((l) => /:\d+: /.test(l) && !l.startsWith('privacy-scan:'));

/** Assert a failing scan reports `rule` at `file:line`, and never prints more than 4 characters of `secret`. */
function assertLeak(result, file, line, rule, secret) {
  assert.equal(result.code, 1, `expected exit 1, got ${result.code}\n${result.out}${result.err}`);
  const re = new RegExp(`${file.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}:${line}: ${rule.replace(/[/.]/g, '\\$&')}\\b`);
  assert.match(result.out, re, `missing "${file}:${line}: ${rule}" in:\n${result.out}`);
  if (secret) {
    assert.ok(result.out.includes(`"${secret.slice(0, 4)}..."`), `the preview is not the first 4 characters:\n${result.out}`);
    for (const part of [secret.slice(0, 12), secret.slice(-12)]) {
      assert.ok(!result.out.includes(part), 'the scan printed more than 4 characters of the secret');
    }
  }
}

// ---- values that look like credentials, assembled at runtime ----------------------------------------------------

const body = (n) => 'Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op8Qr9St0Uv'.repeat(3).slice(0, n);
const KEYS = {
  'api-key/sk': () => 'sk' + '-' + 'proj' + '-' + body(40),
  'api-key/aws': () => 'AK' + 'IA' + 'Q7W3E5R9T1Y2U4I6',
  'api-key/aws asia': () => 'AS' + 'IA' + 'Q7W3E5R9T1Y2U4I6',
  'api-key/huggingface': () => 'h' + 'f_' + body(34),
  'api-key/google': () => 'AI' + 'za' + body(35),
  'api-key/github ghp': () => 'gh' + 'p_' + body(36),
  'api-key/github gho': () => 'gh' + 'o_' + body(36),
  'api-key/github pat': () => 'github' + '_pat_' + body(40),
  'api-key/slack': () => 'xo' + 'xb-' + '1234567890-abcdefghij',
  'pem-header': () => '-----BEGIN ' + 'PRIVATE KEY' + '-----',
};

// ---- a clean build passes ---------------------------------------------------------------------------------------

// CSS class names that start like a key. The scanner passes them; the pre-commit guard's wider pattern would not,
// so they are joined at runtime too.
const SK = 'sk' + '-';

const CLEAN_FILES = {
  'index.html': '<!doctype html>\n<html><head><title>Digital World</title><link rel="stylesheet" href="assets/app.css"></head>\n<body><a href="https://github.com/example/DSA">repo</a><script src="assets/app.js"></script></body></html>\n',
  'assets/app.js': [
    'const world = {t:1700000000000,x:12.5,y:40,z:-3.25};',
    'const stamp = "2026-11-29T10:00:00+01:00";',
    'const big = 1e+100, sum = a+1234567890123;',
    'const v = "react@18.2.0", dep = "three@0.170.0", img = "logo@2x.png";',
    'const colours = [255, 255, 1000], weight = "100 900", uuid = "3f2b8c1e-4d5a-4b6c-9d7e-8f9a0b1c2d3e";',
    'const b64 = "qrs+1234567890123/abcdEFGH0123456789+/=";',
    `const cls = "${SK}fading-circle-spinner-container";`,
    'const u = "http://localhost:8137/api"; // no secrets here',
  ].join('\n'),
  'assets/app.css': `@media (min-width: 600px){.a{margin:0}}\n@font-face{font-family:x;src:url(a@2x.woff2)}\n.${SK}circle-container-spinner{color:red}\n`,
  'assets/app.js.map': JSON.stringify({ version: 3, sources: ['../src/main.ts'], sourcesContent: ['export const a = 1;\n'], mappings: 'AAAA,SAAS;AACT' }),
  'data/world.json': JSON.stringify({ schema: 'sdt.world-state/1', zones: ['z1-nexus'], stats: { commits: 250, ratio: 0.123456789 } }),
  'robots.txt': 'User-agent: *\nAllow: /\n',
};

test('a clean folder passes (exit 0)', () => {
  const r = scan([tree(CLEAN_FILES, 'clean')]);
  assert.equal(r.code, 0, r.out + r.err);
  assert.match(r.out, /privacy-scan: PASS, 6 file\(s\)/);
  assert.equal(findingLines(r.out).length, 0);
});

test('a clean glb passes, a malformed one fails', () => {
  const ok = scan([tree({ 'models/robot.glb': glb({ asset: { version: '2.0' }, nodes: [] }, Buffer.from('binary chunk')) })]);
  assert.equal(ok.code, 0, ok.out + ok.err);
  const bad = scan([tree({ 'models/robot.glb': Buffer.from('not a glb at all, just bytes') })]);
  assert.equal(bad.code, 1);
  assert.match(bad.out, /robot\.glb:0: glb-malformed/);
});

// ---- canaries ---------------------------------------------------------------------------------------------------

for (const { id, token } of CANARIES) {
  test(`planted canary "${id}" fails with file:line: rule and a masked value`, () => {
    const dir = tree({ 'assets/app.js': `const a = 1;\nconst b = 2;\nconst note = "${token}";\n` }, 'canary');
    const r = scan([dir]);
    assertLeak(r, 'app.js', 3, `canary/${id}`, token);
    assert.match(r.out, /"SDT-\.\.\."/, 'the preview shows the first 4 characters');
  });
}

test('canary is found in every file type, encoding and spot a build can carry it', () => {
  const token = CANARIES[0].token;
  const id = CANARIES[0].id;
  const b64 = (pad) => Buffer.from(' '.repeat(pad) + token).toString('base64');
  const variants = {
    'a.map': JSON.stringify({ version: 3, sourcesContent: [`// ${token}\n`] }),
    'a.html': `<!-- ${token} -->`,
    'a.css': `/* ${token} */`,
    'a.txt': token,
    'a.json': JSON.stringify({ note: token }),
    'a.svg': `<svg><desc>${token}</desc></svg>`,
    'escaped.js': `const s = "\\u0053${token.slice(1)}";`,
    'b64-0.js': `fetch("data:text/plain;base64,${b64(0)}")`,
    'b64-1.js': `fetch("data:text/plain;base64,${b64(1)}")`,
    'b64-2.js': `fetch("data:text/plain;base64,${b64(2)}")`,
    'utf16.txt': Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from(`${token}\n`, 'utf16le')]),
    'photo.png': Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0, 1, 2, 3]), Buffer.from(`XMP comment ${token}`), Buffer.from([255, 0, 9])]),
    'models/json-chunk.glb': glb({ asset: { version: '2.0', extras: { note: token } } }),
    'models/bin-chunk.glb': glb({ asset: { version: '2.0' } }, Buffer.from(`xx${token}yy`)),
    [`assets/${token}.json`]: '{}',
  };
  const r = scan([tree(variants, 'variants')]);
  assert.equal(r.code, 1);
  for (const name of Object.keys(variants)) {
    const shown = name.startsWith('assets/SDT') ? 'assets/SDT-....json' : name;
    assert.ok(r.out.includes(shown), `no finding for ${name}\n${r.out}`);
  }
  assert.ok(findingLines(r.out).every((l) => l.includes(`canary/${id}`)), r.out);
  // Includes the file that has the token as its name: the reported path is masked too.
  assert.ok(!r.out.includes(token.slice(0, 12)), 'the scan printed more than 4 characters of the token');
  assert.match(r.out, /assets\/SDT-\.\.\.\.json:0: canary/);
  assert.equal(findingLines(r.out).filter((l) => l.includes('json-chunk.glb')).length, 1, 'a .glb finding is listed once');
});

// ---- key shapes -------------------------------------------------------------------------------------------------

for (const [rule, make] of Object.entries(KEYS)) {
  const name = rule.split(' ')[0];
  test(`planted key shape "${rule}" fails with file:line: rule and a masked value`, () => {
    const secret = make();
    const dir = tree({ 'assets/app.js': `const a = 1;\nconst k = "${secret}";\n` }, 'key');
    assertLeak(scan([dir]), 'app.js', 2, name, secret);
  });
}

test('key shapes are found in text and binary files alike', () => {
  const secret = KEYS['api-key/aws']();
  const r = scan([tree({ 'a.map': `{"sourcesContent":["${secret}"]}`, 'font.woff2': Buffer.concat([Buffer.from([0, 1, 2]), Buffer.from(secret)]) })]);
  assert.match(r.out, /a\.map:1: api-key\/aws/);
  assert.match(r.out, /font\.woff2:1: api-key\/aws/);
});

// ---- private paths ----------------------------------------------------------------------------------------------

const PRIVATE_PATHS = {
  private_vault: 'const p = "private_vault/notes/today.md";',
  private_inputs: 'const p = "private_inputs/photos/ref.jpg";',
  example_code: 'const p = "example_code/some-repo/src";',
  '00-inbox': 'const p = "SecondBrain/00-inbox/idea.md";',
  daily: 'fetch("/daily/2026-11-29.md");',
  people: 'fetch("/people/someone.json");',
  _desks: 'const p = "../../_desks/sonnet/x/src/main.ts";',
  _backup: 'const p = "_backup/2026-11-29-cleanup/MANIFEST.json";',
};

for (const [name, line] of Object.entries(PRIVATE_PATHS)) {
  test(`private path "${name}" fails`, () => {
    const dir = tree({ 'assets/app.js': `const a = 1;\n${line}\n` }, 'path');
    assertLeak(scan([dir]), 'app.js', 2, `private-path/${name}`);
  });
}

test('a JSON-escaped private path ("\\/daily\\/") fails', () => {
  const r = scan([tree({ 'data.json': '{"a":1,\n"b":"\\/daily\\/2026-11-29.md"}' })]);
  assertLeak(r, 'data.json', 2, 'private-path/daily');
});

test('a private path in a file or folder name fails (line 0), even when the content is clean', () => {
  const r = scan([tree({ 'people/ada.json': '{}', 'assets/00-inbox.txt': 'hello', 'private_vault.json': '{}' })]);
  assert.equal(r.code, 1);
  assert.match(r.out, /people\/ada\.json:0: private-path\/people \(file name\)/);
  assert.match(r.out, /00-inbox\.txt:0: private-path\/00-inbox \(file name\)/);
  assert.match(r.out, /private_vault\.json:0: private-path\/private_vault \(file name\)/);
});

test('a symlink inside the build is not followed, and fails', () => {
  const outside = tree({ 'secret.txt': CANARIES[5].token }, 'outside');
  const dir = tree({ 'index.html': '<html></html>' }, 'linked');
  fs.symlinkSync(outside, path.join(dir, 'assets'), 'junction'); // "junction" needs no admin rights on Windows
  const r = scan([dir]);
  assert.equal(r.code, 1, r.out + r.err);
  assert.match(r.out, /assets:0: symlink/);
  assert.ok(!r.out.includes('canary/'), 'the link target was read');
  fs.unlinkSync(path.join(dir, 'assets')); // drop the link itself before the temp folder is cleaned up
});

test('the scanned folder\'s own location is not part of the name check', () => {
  // The parent folder is named like a private path; only paths below the scanned root count.
  const dir = tree({ 'ok.json': '{}' }, 'private_vault-looking-parent');
  assert.equal(scan([dir]).code, 0);
});

test('local absolute paths fail', () => {
  const r = scan([tree({
    'a.js': 'const p = "C:\\\\Users\\\\someone\\\\Desktop\\\\notes.md";',
    'b.js': 'const u = "file:///C:/Users/someone/Documents/x.txt";',
    'c.js': 'const q = "/Users/someone/Desktop/notes.md";',
    'd.js': 'const ok = "/home/runner/work/repo/repo/src/main.ts";',
    'e.js': 'const keys = "/home/someone/.ssh";\nrun(keys);',
  })]);
  assert.match(r.out, /a\.js:1: local-path\/windows/);
  assert.match(r.out, /b\.js:1: local-path\/windows/);
  assert.match(r.out, /c\.js:1: local-path\/unix/);
  assert.match(r.out, /e\.js:1: local-path\/unix/);
  assert.ok(!r.out.includes('d.js'), 'a CI path without a private folder is not a leak');
});

// ---- emails and phones ------------------------------------------------------------------------------------------

for (const email of ['someone@example.com', 'first.last+tag@mail.example.org', 'owner@gmail.com']) {
  test(`email shape "${email}" fails (example.com counts: the scan is about shapes)`, () => {
    assertLeak(scan([tree({ 'about.html': `<p>\nmail ${email} now</p>` })]), 'about.html', 2, 'email', email);
  });
}

const PHONES = ['+353 87 123 4567', '+353871234567', '+1 (555) 123-4567', '(555) 123-4567', '555-123-4567', '087 123 4567', '01 234 5678', '07700 900123'];
for (const phone of PHONES) {
  test(`phone shape "${phone}" fails`, () => {
    assertLeak(scan([tree({ 'about.html': `<p>\ncall ${phone}.</p>` })]), 'about.html', 2, 'phone');
  });
}

test('a phone number followed by another number on the same line is still caught', () => {
  const r = scan([tree({ 'a.txt': 'call +353 87 123 4567 2026\nor 0871 234 5678 today' })]);
  assert.match(r.out, /a\.txt:1: phone/);
  assert.match(r.out, /a\.txt:2: phone/);
});

// ---- allowlist --------------------------------------------------------------------------------------------------

const allow = (entries) => jsonFile('allow.json', { schema: 'sdt.privacy-allowlist/1', entries });
const REASON = 'Fictional address used in a public example.';

test('an allowlisted value passes and is counted; the same value elsewhere still fails', () => {
  const dir = tree({ 'docs/example.json': '{"mail":"someone@example.com"}', 'other/real.json': '{"mail":"someone@example.com"}' });
  // Paths outside the repo are matched by absolute path (posix slashes); a folder entry ends with "/".
  const abs = (f) => path.join(dir, f).split(path.sep).join('/');
  for (const scope of [abs('docs/example.json'), abs('docs/')]) {
    const r = scan([dir], { allowlist: allow([{ rule: 'email', value: 'someone@example.com', path: scope, reason: REASON }]) });
    assert.equal(r.code, 1);
    assert.match(r.out, /real\.json:1: email/);
    assert.ok(!r.out.includes('example.json'), r.out);
    assert.match(r.out, /\(1 allowlisted\)/);
  }
  // A file entry is not a prefix match, and neither is a folder entry without the trailing "/".
  for (const scope of [abs('docs/example'), abs('docs')]) {
    const r = scan([dir], { allowlist: allow([{ rule: 'email', value: 'someone@example.com', path: scope, reason: REASON }]) });
    assert.match(r.out, /\(0 allowlisted\)/, scope);
  }
  // Without a path the entry allows the value everywhere.
  const all = scan([dir], { allowlist: allow([{ rule: 'email', value: 'Someone@Example.com', reason: REASON }]) });
  assert.equal(all.code, 0, all.out);
  assert.match(all.out, /2 allowlisted/);
});

test('an allowlisted value never hides a different, escaped value on the same (minified) line', () => {
  // The second address only matches after unescaping ("o" is "o").
  const dir = tree({ 'app.js': 'a="someone@example.com";b="\\u006fther.person@example.org";' });
  const r = scan([dir], { allowlist: allow([{ rule: 'email', value: 'someone@example.com', reason: REASON }]) });
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, /app\.js:1: email/);
});

test('an allowlist entry for a canary, key shape or PEM header is refused (exit 2)', () => {
  const dir = tree(CLEAN_FILES);
  for (const rule of ['canary', 'api-key', 'pem-header']) {
    const r = scan([dir], { allowlist: allow([{ rule, value: 'whatever', reason: REASON }]) });
    assert.equal(r.code, 2, `rule ${rule}`);
    assert.match(r.err, /can never be allowlisted/);
  }
});

test('an allowlist entry without a reason or a value is refused (exit 2)', () => {
  const dir = tree(CLEAN_FILES);
  assert.equal(scan([dir], { allowlist: allow([{ rule: 'email', value: 'a@example.com', reason: '' }]) }).code, 2);
  assert.equal(scan([dir], { allowlist: allow([{ rule: 'email', reason: REASON }]) }).code, 2);
});

// ---- exit codes, output format and configuration ----------------------------------------------------------------

test('exit 1 lists every finding as file:line: rule, sorted, with a summary line', () => {
  const r = scan([tree({
    'b.js': `${'x\n'.repeat(4)}const k = "${KEYS['api-key/google']()}";`,
    'a.html': `<p>${'someone@example.com'}</p>\nprivate_vault/x`,
  })]);
  assert.equal(r.code, 1);
  const lines = findingLines(r.out);
  assert.equal(lines.length, 3, r.out);
  for (const l of lines) assert.match(l, /^\S.*:\d+: [a-z0-9_-]+(\/[a-z0-9_-]+)?( |$)/);
  assert.match(lines[0], /a\.html:1: email/);
  assert.match(lines[1], /a\.html:2: private-path\/private_vault/);
  assert.match(lines[2], /b\.js:5: api-key\/google/);
  assert.match(r.out, /privacy-scan: FAIL, 3 finding\(s\) in 2 file\(s\)/);
});

test('with no path and no apps/world/dist: "nothing to scan", exit 0; with a build: scans it', () => {
  // A stand-in repo: scripts/ next to apps/, so the script resolves its default folder like it does in the real repo.
  const repo = fresh('repo');
  fs.mkdirSync(path.join(repo, 'scripts'));
  fs.copyFileSync(SCRIPT, path.join(repo, 'scripts', 'privacy-scan.mjs'));
  fs.copyFileSync(REAL_CANARIES, path.join(repo, 'scripts', 'privacy-canaries.json'));
  fs.writeFileSync(path.join(repo, 'scripts', 'privacy-allowlist.json'), JSON.stringify({ schema: 'sdt.privacy-allowlist/1', entries: [] }));
  const run = () => {
    const r = spawnSync(process.execPath, [path.join(repo, 'scripts', 'privacy-scan.mjs')], { encoding: 'utf8', cwd: repo });
    return { code: r.status, out: r.stdout, err: r.stderr };
  };

  const none = run();
  assert.equal(none.code, 0, none.out + none.err);
  assert.match(none.out, /nothing to scan, apps\/world\/dist\/ does not exist yet/);

  const dist = path.join(repo, 'apps', 'world', 'dist');
  fs.mkdirSync(path.join(dist, 'assets'), { recursive: true });
  fs.writeFileSync(path.join(dist, 'index.html'), '<html></html>');
  assert.match(run().out, /PASS, 1 file\(s\) scanned in apps\/world\/dist/);

  fs.writeFileSync(path.join(dist, 'assets', 'index.js'), `x();\ny("${CANARIES[1].token}");`);
  const leak = run();
  assert.equal(leak.code, 1);
  assert.match(leak.out, /apps\/world\/dist\/assets\/index\.js:2: canary\/vault-person/);
});

test('an explicit path that does not exist is an error (exit 2), not a pass', () => {
  const r = scan([path.join(TMP, 'does-not-exist')]);
  assert.equal(r.code, 2);
  assert.match(r.err, /path not found/);
});

test('an explicit file path is scanned too', () => {
  const dir = tree({ 'one.js': `const t = "${CANARIES[2].token}";` });
  assertLeak(scan([path.join(dir, 'one.js')]), 'one.js', 1, 'canary/vault-daily');
});

test('a broken or unsafe canary file fails closed (exit 2)', () => {
  const dir = tree(CLEAN_FILES);
  const bad = (canaries, schema = 'sdt.privacy-canaries/1') => scan(['--canaries', jsonFile('c.json', { schema, canaries }), dir]);
  assert.equal(bad([]).code, 2, 'no canaries');
  assert.equal(bad([{ id: 'x-real', token: 'a real person name' }]).code, 2, 'real-looking data is refused');
  assert.equal(bad([{ id: 'short', token: 'SDT-CANARY-abc' }]).code, 2, 'too short');
  assert.equal(bad([{ id: 'ok-one', token: 'SDT-CANARY-0123456789abcdef' }], 'other').code, 2, 'wrong schema');
  const dup = { id: 'ok-one', token: 'SDT-CANARY-0123456789abcdef' };
  assert.equal(bad([dup, dup]).code, 2, 'duplicate');
  assert.equal(bad([dup]).code, 0, 'a valid custom list works');
  const notJson = path.join(fresh('cfg'), 'c.json');
  fs.writeFileSync(notJson, '{ nope');
  assert.equal(scan(['--canaries', notJson, dir]).code, 2, 'not JSON');
  assert.equal(scan(['--canaries', path.join(TMP, 'missing.json'), dir]).code, 2, 'missing file');
});

test('unknown options are refused (exit 2); --help exits 0', () => {
  assert.equal(scan(['--frobnicate']).code, 2);
  const help = scan(['--help']);
  assert.equal(help.code, 0);
  assert.match(help.out, /usage: node scripts\/privacy-scan\.mjs/);
});

test('the shipped canary file has distinct, obviously fake tokens', () => {
  assert.ok(CANARIES.length >= 5);
  assert.equal(new Set(CANARIES.map((c) => c.token)).size, CANARIES.length);
  for (const c of CANARIES) assert.match(c.token, /^SDT-CANARY-[0-9a-f]{16,64}$/);
});

test('the shipped config passes the contract examples (fictional data) via the shipped allowlist', () => {
  const r = scan([path.join('packages', 'world-data', 'schema', 'examples')], { allowlist: null });
  assert.equal(r.code, 0, r.out + r.err);
  assert.match(r.out, /PASS, \d+ file\(s\)[^\n]*0 findings, \d+ allowlisted/); // counts grow with new contracts
});

test('the shipped allowlist does not let those fixture strings through in a build', () => {
  const dir = tree({
    'hooks.json': '{"source_note":"00-inbox/watched/example/example.md"}',
    'about.json': '{"mail":"someone@example.com"}',
  });
  const r = scan([dir], { allowlist: null });
  assert.equal(r.code, 1, r.out + r.err);
  assert.match(r.out, /hooks\.json:1: private-path\/00-inbox/);
  assert.match(r.out, /about\.json:1: email/);
  assert.match(r.out, /\(0 allowlisted\)/);
});

// ---- helpers ----------------------------------------------------------------------------------------------------

/** A minimal binary glTF: header, JSON chunk (space padded), optional BIN chunk (zero padded). */
function glb(json, bin = null) {
  const pad = (buf, fill) => Buffer.concat([buf, Buffer.alloc((4 - (buf.length % 4)) % 4, fill)]);
  const chunk = (type, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32LE(data.length, 0);
    head.writeUInt32LE(type, 4);
    return Buffer.concat([head, data]);
  };
  const chunks = [chunk(0x4e4f534a, pad(Buffer.from(JSON.stringify(json)), 0x20))];
  if (bin) chunks.push(chunk(0x004e4942, pad(bin, 0)));
  const body = Buffer.concat(chunks);
  const header = Buffer.alloc(12);
  header.writeUInt32LE(0x46546c67, 0);
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(12 + body.length, 8);
  return Buffer.concat([header, body]);
}
