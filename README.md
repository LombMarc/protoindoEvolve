# Phonolinguistic Evolution Engine

A small framework for modelling and applying phonetic evolution rules
(e.g. Proto-Indo-European → Proto-Germanic → …) as a graph of **Stages**,
**Laws**, and **Rules**, with a web UI to build that graph and run words
through it.

## How it works

The data model has four pieces:

- **Stage** — a point in linguistic time (`PIE`, `PreGmc`, `EarlyPGmc`, …).
- **Law** — a named group of Rules that moves one Stage to another, e.g.
  "Grimm's Law".
- **Rule** — one regex transformation (`fromPattern` → `toReplacement`)
  inside a Law, applied in a fixed `orderInLaw` sequence.
- **Precedence** — an explicit exception: "Rule A must run before Rule B",
  even across two different Laws, overriding the natural `orderInLaw`.

To evolve a word from a given Stage, the engine:
1. Collects every Rule attached to that Stage.
2. Orders them — by `orderInLaw`, with any Precedence edges applied as
   overrides (a topological sort, so exceptions always win).
3. Runs each Rule's regex substitution on the word in that order, recording
   every step (including no-op attempts) for the trace shown in the UI.

Two interchangeable storage backends implement this model with the same
function signatures, selected via the `DB_BACKEND` environment variable:

| File                | Backend  |
|----------------------|----------|
| `db_sqlite.py`, `models_sqlite.py`, `evolution_sqlite.py` | SQLite (default) |
| `db.py`, `models.py`, `evolution.py`                       | Neo4j (optional) |

**Important:** rule patterns commonly need `\K`, backreferences, and
variable-length lookbehind — none of which Python's stdlib `re` module
supports. The evolution engine uses the third-party `regex` package
instead (`import regex as re`), which does support them.

## Rule file format

Instead of entering every Stage/Law/Rule by hand, you can write a rule set
as a `.txt` file and bulk-import it (via the **Import Rules File** card in
the FE, or `import_rules_cli.py` from the command line):

```
ḱ                       > "k";    ǵ(ʰ)?      > "g";
m̥                       > "um";
# PrePGmc > EarlyPGmc:
m$                      > "n";    m(?=θ|t|d) > "n";
# EarlyPGmc > LatePGmc:
ɣʷ(?=[^ɑeiu])           > "g";    ɣʷ         > "w";
```

- Each rule is `pattern > "replacement";`. Multiple rules can share one
  line, separated by `;` — whitespace around `>` and `;` is ignored, so
  columns can be aligned freely.
- Replacements may mix a quoted literal with a bare backreference, e.g.
  `"ą"\2` or `\1"ːː"`; these are flattened automatically into a normal
  `regex`-module replacement string.
- A line of the form `# StageA > StageB:` starts a new Law: every rule
  from there to the next such header (or EOF) belongs to a Law moving
  words from `StageA` to `StageB`.
- Rules before the first header belong to an implicit Law whose source is
  the configured "initial stage" (`PIE` by default) and whose target is
  inferred from the first header's source stage.
- Any other `#` line is an ordinary ignored comment.

Re-importing the same file is safe — existing Stages/Laws/Rules are
detected and reused rather than duplicated.

The full walkthrough (with FE steps for evolving a word, adding a stage,
adding a rule, and building a whole new evolution chain) lives in
[`docs/usage-guide.md`](docs/usage-guide.md) — it's also rendered directly
inside the app under the **📖 Docs** tab. For raw API / curl examples, see
[`docs.md`](docs.md).

## How to start the app

**1. Install dependencies:**
```bash
pip3 install -r requirements.txt
```

**2. Configure `.env`** in the project root:
```bash
DB_BACKEND=sqlite          # default; omit to also use sqlite
SQLITE_PATH=phono.db       # created automatically on first run
```
(If you want the Neo4j backend instead, set `DB_BACKEND=neo4j` and add
`NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD`, plus `pip install neo4j`.)

**3. Run it:**
```bash
python3 app.py
```
This creates `phono.db` (from `schema.sql`) on first connection if it
doesn't exist yet, and starts the server on `http://localhost:5050`.

**4. Load some rules.** The database starts empty — either:
- upload a rules `.txt` file via **Add Data → Import Rules File** in the
  browser, or
- run it from the command line first: `python import_rules_cli.py your_rules.txt`

**5. Open the app** at `http://localhost:5050` and use the **🚀 Evolve
Word** tab, or check **📖 Docs** for the full guide.

## Project structure

```
app.py                  Flask app (backend-agnostic route layer)
db_sqlite.py             SQLite connection, mimics the neo4j driver's session API
models_sqlite.py         Stage/Law/Rule CRUD (SQLite)
evolution_sqlite.py      Rule ordering + regex application engine (SQLite)
schema.sql               SQLite table definitions
db.py / models.py / evolution.py   Same, for the optional Neo4j backend
rule_import.py            Parser + idempotent importer for rules .txt files
import_rules_cli.py       Command-line rules importer (no server needed)
index.html / script.js    Frontend (Bootstrap + Cytoscape.js + marked.js)
docs/usage-guide.md       FE usage guide, rendered in the Docs tab
docs.md                   API / curl reference
```