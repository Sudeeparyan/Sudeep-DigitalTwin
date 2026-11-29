# Result — `SDT-DATA-002`: Portfolio Extractor → Biography Bundle

- **Agent:** `sonnet5` · **Date:** 2026-11-29 · **Branch:** `lane/sonnet5/SDT-DATA-002` (from `4918e87`, not pushed)
- **Brief:** [SDT-DATA-002](../plans/briefs/SDT-DATA-002.md) · `AGENTS.md` R16, R19, R20

## What changed

| Path | What |
|---|---|
| `scripts/extract-portfolio.mjs` | Extractor with `--check` and `--out <dir>`. Validates with the generated Zod schema before it writes. Deletes nothing |
| `packages/world-data/biography/biography.json` | The bundle, `sdt.biography/1` |
| `packages/world-data/biography/assets/`, `licences.json` | 5 images, one row each (source, author, licence, SHA-256, size, review note) |
| `packages/world-data/biography/biography.test.ts` | 15 tests: schema, field-level source match, privacy, assets, determinism |

No schema, generated file, `package.json` or dependency changed.

**Counts:** education 4 · experience 3 · projects 11 (14 in the source, 3 held back) · certifications 10 · skill groups 6 (39 skills) · images 5 (835,454 bytes, largest 383,400, none over 500 KB).

**Sources:** `components/{Education,Experience,Projects,Skills,Contact}.jsx`; `dashboard.jsx` for certificates (`Certifications.jsx` holds no data); `VISION.md` §4 *Profile Identity* for name, headline and summary; the city and country in the Contact map link for `location`.

## Parser choice

`@babel/parser` **7.29.2**, installed by the extractor into an OS temp folder (`SDT_PARSER_DIR` overrides it) and imported by absolute path. A real parser was chosen over a hand-written one because the data sits inside component files, with image imports and JSX attributes.

- The extractor refuses a folder whose npm lockfile does not show the pinned version and `sha512` integrity. This checks what npm installed; it does not re-hash the files on later runs.
- npm also puts the parser's declared dependency there (`@babel/types` and its two helpers, not pinned). The parser's `lib/index.js` has no `require()` calls, so only that package is loaded. Install scripts are off.
- Source files are parsed, never executed. Data values that are not plain literals or imports throw.
- If the parser cannot be installed the extractor exits 3 and the determinism test is **skipped**; the other 14 tests do not need the parser. A CI run should show `skipped 0`.
- The field-level tests read the same sources with regular expressions, so they are a second, independent reading.

## Rules the extractor applies

| Case | Result |
|---|---|
| Project in the category the portfolio marks "Data cannot be displayed due to confidentiality agreement" | Held back (3). Titles are not printed |
| `objective` copied from an earlier project (S-Movies, Weather, Planner) | `summary` = that project's own `projectDetails.challenge` |
| `tools` or live link copied from an earlier project (same three) | `tech: []`, `url: null` |
| YouTube link whose id is not a video id (Rover, Quadcopter) | `url: null` |
| Link containing a run of 10 or more digits (AI Finance) | `url: null` |
| Repo not on the list confirmed public under `Sudeeparyan` (`gh repo list`, 2026-11-29) | `repo: null` |
| Repo under another owner (AI Notebook) | `repo: null` |
| Image not reviewed and approved, or over 500 KB | Next image in the project's list, else `image: null` |
| One certificate link used for two certificates (Machine Learning, Data structures and Algorithms) | `url: null` on both |
| `tools` string ending in a full stop | The full stop is dropped |
| Blank grade (MSc) | `highlights: []` |
| `Contact.jsx` | Allowlist: GitHub and LinkedIn links, map city and country. Nothing else goes into the bundle |

Other text is verbatim apart from trimming, including source typos such as the double full stop in the AI Knowledge Base summary.

## Left out: the schema cannot express it (for the lead; nothing was worked around)

1. **Experience section descriptions.** 11 of 15 are over the 300-character highlight limit (up to 419). Carrying only the 4 that fit would be lopsided, so none are carried and no text is cut or split. `highlights` holds the card line (if any), then each role block's title followed by its section titles. This drops concrete facts. Suggested: `details[] {title, text}` with a higher cap.
2. **Roles inside one employer.** Soliton has three role blocks and one shared period, so it is one entry whose `role` is the card title. The experience source gives no per-role dates.
3. **Project fields:** challenge, role and actions, outcome, timeline, category and extra carousel images have no field.
4. **`project.repo` has no owner**, so a repository of another owner cannot be linked.
5. **Publications (2) and awards (2)** have no section.
6. `certification.issuer` is required but the source has none, so it is the platform read from the link host. All `date` values are null. For the two certificates with a shared link, confirm the issuer too.
7. Education has no grade field, so the grade line is a highlight.

## Left out: privacy, source gaps or choice

- **Recommendation list (5):** names other people.
- **Contact phone, e-mail, messaging link and form:** not extracted.
- **`experience.skills`** is `[]` and **`experience.location`** is null: the portfolio gives neither.
- **Skill icon carousel and About / Interests text:** not used. `skill_groups` is the categorised list only.
- **Company logos and personal photos:** no schema field uses them; not copied.
- **Images:** AI Academy, S-Cart, S-Movies, Weather, Planner and Quadcopter have `image: null`. AI Finance uses a later carousel image. Reasons are in the extractor output below.

## Owner / lead decisions

| Question | How to change it |
|---|---|
| Release the 3 held-back projects? | `HOLD_BACK_CATEGORIES`, then update the test |
| Correct repo links? AI Academy, Rover and Quadcopter have `repo: null`. Public repos `AI_Academy`, `Rover-` and `Quadcopter` exist, but the portfolio does not link them, so they were not assumed | `PUBLIC_REPOS` plus a source override |
| Approve more images, or allow some over 500 KB? | `IMAGE_REVIEW`, `MAX_IMAGE_BYTES`, then the pinned list in the test |
| Confirm "Owner-authored" for the AI Academy family screenshots (co-founded product) | `licences.json` is generated: change the constants |
| Give S-Movies, Weather and Planner their own tools and objectives | Fix at the portfolio source, or add reviewed text |

## For the lead at merge

1. Add the test to `packages/world-data/package.json` (outside this task's `touches`): `"test:ts": "node --test contract-tests/roundtrip.test.ts biography/biography.test.ts"`. Run by hand today: 50 tests, 50 pass.
2. On a clean CI runner that test fetches the parser from the npm registry.
3. Optional: export the bundle from the package for `apps/world` and `/portfolio`; add a `CREDITS.md` line for the 5 owner-authored images (R19).
4. `SDT-QA-001` is not merged. Its unfinished scanner (SHA-256 `549948dd…`) was run read-only from its desk; run the merged version again.

## Checks (real output)

### Extractor run twice (new parser folder), hashes compared

```text
$ node scripts/extract-portfolio.mjs        # run 1: exit 0
$ sha256sum biography.json licences.json assets/*
e50a160baf22620adf3f45186b47c58d1121b74d1df1f0d289deb71fb8a801e8 *biography.json
72d52281aebc8acae72c7f06c379f553c58b2c5bbb93a094789ff73e02a31af2 *licences.json
89799bcbb2b1a53c472dac5029f379ab34599aa7343d139273199ab81b911a0f *assets/ai-finance.png
1d2f7170544bef86c9e5d4cf4ff143863672f09d2c5ede428cd87c9b22e5e6b2 *assets/ai-knowledge-base.png
ecbadbc4ef6d4bb6ab80278836623f1214e4febb227189441a445ca29334975f *assets/ai-notebook.png
499d76f9ad700988b5e5b706ffdedcf6ecb14fa0dcc8d453ac0d78ce31f62fce *assets/ai-solution-builder.png
909e47fd93d9c10c23c605c8e846b4c319825c953174af1b711429181f80da1d *assets/self-driving-rover.jpg
$ node scripts/extract-portfolio.mjs        # run 2: exit 0
$ sha256sum biography.json licences.json assets/*
e50a160baf22620adf3f45186b47c58d1121b74d1df1f0d289deb71fb8a801e8 *biography.json
72d52281aebc8acae72c7f06c379f553c58b2c5bbb93a094789ff73e02a31af2 *licences.json
89799bcbb2b1a53c472dac5029f379ab34599aa7343d139273199ab81b911a0f *assets/ai-finance.png
1d2f7170544bef86c9e5d4cf4ff143863672f09d2c5ede428cd87c9b22e5e6b2 *assets/ai-knowledge-base.png
ecbadbc4ef6d4bb6ab80278836623f1214e4febb227189441a445ca29334975f *assets/ai-notebook.png
499d76f9ad700988b5e5b706ffdedcf6ecb14fa0dcc8d453ac0d78ce31f62fce *assets/ai-solution-builder.png
909e47fd93d9c10c23c605c8e846b4c319825c953174af1b711429181f80da1d *assets/self-driving-rover.jpg
$ diff run1.sha run2.sha
(no differences)

$ node scripts/extract-portfolio.mjs --check | tail -1
check: 7 files match a fresh extraction
```

### Extractor output (run 2)

```text
parser: @babel/parser 7.29.2 (lockfile integrity matches the pin)
counts: education 4, experience 3, projects 11, certifications 10, skill groups 6, skills 39, images 5
image bytes: 835454
left out or changed (44):
  - 3 projects held back: category 'soliton' is marked confidential in the portfolio
  - project "AI Academy": repo is null: the linked repository is not on the verified public list
  - project "AI Academy": image not copied: Images/Projects/AI-Academy/AI_Academy.png (not reviewed)
  - project "AI Academy": image not copied: Images/Projects/AI-Academy/AI_Academy2.png (not approved for publication; needs the owner's review (R16))
  - project "AI Academy": image not copied: Images/Projects/AI-Academy/AI_Academy3.png (not approved for publication; needs the owner's review (R16))
  - project "AI Academy": image is null
  - project "AI Notebook": repo is null: it belongs to another GitHub owner, which the schema cannot express
  - project "AI Solution Builder": repo is null: the linked repository is not on the verified public list
  - project "AI Finance": live link dropped: contains a long account-like number
  - project "AI Finance": repo is null: the linked repository is not on the verified public list
  - project "AI Finance": image not copied: Images/Projects/AI-Academy/AI_Finance1.png (not approved for publication; needs the owner's review (R16))
  - project "AI Finance": image not copied: Images/Projects/AI-Academy/AI_Finance2.png (not approved for publication; needs the owner's review (R16))
  - project "AI Finance": image not copied: Images/Projects/AI-Academy/AI_Finance3.png (not reviewed)
  - project "S-Cart (E-commerce Prototype)": image not copied: Images/Projects/S-cart.png (not reviewed)
  - project "S-Cart (E-commerce Prototype)": image not copied: Images/Projects/S-cart1.png (not reviewed)
  - project "S-Cart (E-commerce Prototype)": image not copied: Images/Projects/S-cart2.png (not reviewed)
  - project "S-Cart (E-commerce Prototype)": image not copied: Images/Projects/S-cart3.png (cannot be confirmed as wholly owner-authored (R19))
  - project "S-Cart (E-commerce Prototype)": image is null
  - project "S-Movies (E-commerce Prototype)": objective repeats an earlier project, so summary is projectDetails.challenge
  - project "S-Movies (E-commerce Prototype)": tools list repeats an earlier project, so tech is empty
  - project "S-Movies (E-commerce Prototype)": live link dropped: repeats an earlier project's link
  - project "S-Movies (E-commerce Prototype)": image not copied: Images/Projects/S-Movies.png (not reviewed)
  - project "S-Movies (E-commerce Prototype)": image not copied: Images/Projects/S-Movies2.png (not reviewed)
  - project "S-Movies (E-commerce Prototype)": image is null
  - project "Weather Applications": objective repeats an earlier project, so summary is projectDetails.challenge
  - project "Weather Applications": tools list repeats an earlier project, so tech is empty
  - project "Weather Applications": live link dropped: repeats an earlier project's link
  - project "Weather Applications": image not copied: Images/Projects/weather_app.jpg (cannot be confirmed as wholly owner-authored (R19))
  - project "Weather Applications": image is null
  - project "Planner": objective repeats an earlier project, so summary is projectDetails.challenge
  - project "Planner": tools list repeats an earlier project, so tech is empty
  - project "Planner": live link dropped: repeats an earlier project's link
  - project "Planner": image is null: the portfolio shows only a placeholder
  - project "Self-Driving Rover": live link dropped: placeholder YouTube link (not a video id)
  - project "Self-Driving Rover": repo is null: the linked repository is not on the verified public list
  - project "Quadcopter": live link dropped: placeholder YouTube link (not a video id)
  - project "Quadcopter": repo is null: the linked repository is not on the verified public list
  - project "Quadcopter": image not copied: Images/Projects/Quadcopter.jpeg (not reviewed)
  - project "Quadcopter": image is null
  - publicationsData: 2 entries left out (no publications field in the schema)
  - awardsData: 2 entries left out (no awards field in the schema)
  - lorData: 5 entries left out (names other people (R16))
  - certificate "Machine Learning": link dropped (the same link is used for two different certificates)
  - certificate "Data structures and Algorithms": link dropped (the same link is used for two different certificates)
sha256 biography.json e50a160baf22620adf3f45186b47c58d1121b74d1df1f0d289deb71fb8a801e8
sha256 licences.json  72d52281aebc8acae72c7f06c379f553c58b2c5bbb93a094789ff73e02a31af2
wrote 0 of 7 files (the rest were already identical)
```

The test also runs the extractor twice into two empty folders and compares both with the committed files.

### Test

```text
$ cd packages/world-data && node --test biography/biography.test.ts     # per-test durations trimmed
✔ biography.json validates against the generated Zod schema
✔ ids are unique inside each section
✔ education: each entry matches its <EducationItem> in Education.jsx
✔ experience: each entry matches its card in Experience.jsx
✔ projects: each entry matches its object in Projects.jsx
✔ projects: exactly the reviewed repos, links and images are published
✔ projects: nothing from a held-back project is in the bundle
✔ skills: groups match Skills.jsx
✔ certifications: each entry matches its line in dashboard.jsx
✔ person: matches VISION.md §4 and the profile links in Contact.jsx
✔ privacy: the detectors catch fictional samples
✔ privacy: no e-mail, phone number or street address in the bundle
✔ privacy: the contact details and other people named in the source are not in the bundle
✔ assets: each image is referenced, licensed, small, an exact copy and free of metadata
✔ extractor: two runs are byte-identical and equal the committed bundle
ℹ tests 15
ℹ suites 0
ℹ pass 15
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1441.8587
```

**The tests can fail.** The bundle was broken one way at a time, then restored (0 failures after). Each change failed the determinism test plus the ones named:

| Change | Also failed |
|---|---|
| A grade changed from 94% to 95% | education match |
| A fictional phone number added to the summary | privacy detectors on the bundle, person match |
| The real contact e-mail planted (read from the source at run time) | both bundle privacy tests, project match |
| An experience highlight dropped | experience match |
| An unlisted repo name added | project match, pinned repos |
| An `email` field added | schema, privacy detectors on the bundle |
| A stray file in `assets/` | assets |

### Other checks

```text
$ node <SDT-QA-001 desk>/scripts/privacy-scan.mjs packages/world-data/biography scripts/extract-portfolio.mjs
privacy-scan: PASS, 9 file(s) scanned in packages/world-data/biography, scripts/extract-portfolio.mjs, 0 findings, 0 allowlisted.

Pydantic 2.14.4, generated/py/biography.py:  Biography: valid; projects 11 certifications 10
node scripts/codegen.mjs --check:            generated/ matches 15 schemas (32 files)
existing contract tests:                     TypeScript 35 pass, 0 fail; Python 5 tests OK
new parser folder + unreachable registry:    exit 3 (ECONNREFUSED)
```

A one-off local check searched the extractor, bundle, licence file and test for the contact e-mail and number and for the names of the owner's non-public repositories: no hits.

### Asset and file sizes (bytes; the total is the 5 images)

```text
  97508  assets/ai-finance.png
 166060  assets/ai-knowledge-base.png
  91251  assets/ai-notebook.png
 383400  assets/ai-solution-builder.png
  97235  assets/self-driving-rover.jpg
  13570  biography.json
   1885  licences.json
835454	total
```

The 5 copies are byte-identical to their vendored sources. The test finds no EXIF, XMP, IPTC or comment segments in the JPEG and no text or EXIF chunks in the PNGs. Each copied image was opened and looked at before approval.
