# Phonolinguistic Evolution Engine — Usage Guide

This app models phonetic evolution (e.g. Proto-Indo-European → Proto-Germanic → …)
as a graph of **Stages**, **Laws**, and **Rules**, and applies that graph to
transform an input word. It runs on SQLite by default (`DB_BACKEND=sqlite`),
with Neo4j still available as an alternate backend.

## 1. Concepts

| Concept       | What it is                                                                 |
|---------------|-----------------------------------------------------------------------------|
| **Stage**     | A linguistic snapshot in time, e.g. `PIE`, `PreGermanic`, `EarlyPGmc`.      |
| **Law**       | A named group of rules that moves one Stage to another, e.g. "Grimm's Law". |
| **Rule**      | One regex transformation (`fromPattern` → `toReplacement`) inside a Law, applied in `orderInLaw` sequence. |
| **Precedence**| An explicit exception: "Rule A (possibly from a different Law) must run before Rule B", overriding the natural `orderInLaw` sequence. |

A word is evolved by finding every Rule attached to a given start Stage,
ordering them (by `orderInLaw`, then by any Precedence overrides), and
running them through `re.sub()` one after another.

**Important — regex engine:** many of your rules use `\K`, backreferences,
and variable-length lookbehind (`(?<=[^aáeéioóu])`). These need the
third-party `regex` package, not Python's stdlib `re`. Make sure it's
installed:
```bash
pip install regex
```
`evolution_sqlite.py` already imports it as `import regex as re`.

## 2. Running the app

```bash
export DB_BACKEND=sqlite      # default, can be omitted
python app.py
```
The SQLite file (`phono.db` by default, see `SQLITE_PATH` in `.env`) and its
tables are created automatically on first run from `schema.sql`. Check it's
up with:
```bash
curl http://localhost:5050/api/health
```

The database starts **empty** — no stages, laws, or rules exist until you
create them via the API, as shown below.

---

## 3. How to evolve a word from PIE to a target language

Evolution is driven by whatever Stages/Laws/Rules you've defined (see
sections 4–5 for how to add them). Once at least one Stage and Law with
Rules exist:

**Step 1 — check what stages/laws exist**
```bash
curl http://localhost:5050/api/stages
curl http://localhost:5050/api/laws/PIE      # laws whose source stage is PIE
```

**Step 2 — evolve a word from a given stage**
```bash
curl -X POST http://localhost:5050/api/evolve \
  -H "Content-Type: application/json" \
  -d '{"word": "ḱm̥tóm", "startStage": "PIE"}'
```
Response:
```json
{
  "original": "ḱm̥tóm",
  "final": "kumtóm",
  "steps": [
    { "rule": "ḱ → k", "law": "Grimm's Law", "intermediate": "kmtóm" },
    { "rule": "m̥ → um (no match)", "law": "Grimm's Law", "intermediate": "kmtóm" }
  ]
}
```
`steps` gives you the full trace — one entry per rule attempted, in the
order it was actually applied — which is what you'd feed into the
step-by-step timeline visualisation.

**Note on multi-stage chains.** `/api/evolve` only applies rules whose
`sourceStage` is exactly the `startStage` you pass in — it does **not**
automatically hop across several Laws in one call (e.g. straight from `PIE`
all the way to `OldEnglish`). To evolve a word across a full chain
(`PIE → PreGmc → EarlyPGmc → LatePGmc → …`), call `/api/evolve` once per
stage, feeding each response's `"final"` word in as the next call's
`"word"`, with `"startStage"` set to that stage's name:
```bash
# PIE -> PreGmc
curl -X POST http://localhost:5050/api/evolve -d '{"word":"ḱm̥tóm","startStage":"PIE"}' ...
# take "final" from the response, e.g. "kumtóm", then:
# PreGmc -> EarlyPGmc
curl -X POST http://localhost:5050/api/evolve -d '{"word":"kumtóm","startStage":"PreGmc"}' ...
```
(If you'd rather have one call walk the whole chain automatically, that's a
small change to `evolution_sqlite.py` — let me know and I'll add it.)

---

## 4. How to add a new rule

A rule always belongs to an existing Law, and that Law's `source_stage`/
`target_stage` must already exist as Stages.

**Step 1 — find the Law's id**
```bash
curl http://localhost:5050/api/laws/PIE
# => [{"id": 1, "name": "Grimm's Law", "description": "..."}]
```

**Step 2 — add the rule**
```bash
curl -X POST http://localhost:5050/api/rules \
  -H "Content-Type: application/json" \
  -d '{
    "fromPattern": "ḱ",
    "toReplacement": "k",
    "orderInLaw": 1,
    "lawId": 1,
    "sourceStage": "PIE",
    "targetStage": "PGmc"
  }'
```
`orderInLaw` controls where it falls in the sequence relative to other
rules in the same Law (lower runs first).

**Step 3 (optional) — declare an exception**
If this rule (or a rule from a *different* Law) must run before another
specific rule regardless of `orderInLaw`, add a precedence edge:
```bash
curl -X POST http://localhost:5050/api/rules/precedence \
  -H "Content-Type: application/json" \
  -d '{"ruleAId": 1, "ruleBId": 5}'
```
This means "rule 1 must be applied before rule 5" — exactly the cross-law
exception case you described (e.g. a Grimm's Law rule that must precede a
Verner's Law rule).

**Verify:**
```bash
curl "http://localhost:5050/api/rules?lawId=1"
```

---

## 5. How to add a full new language evolution (a new chain of stages)

A "language evolution" is just a chain of Stages connected by Laws, each
Law carrying its own Rules. Example: PIE → PreGermanic → EarlyPGmc → LatePGmc.

**Step 1 — create the stages**
```bash
curl -X POST http://localhost:5050/api/stages -d '{"name": "PIE", "description": "Proto-Indo-European"}'
curl -X POST http://localhost:5050/api/stages -d '{"name": "PreGmc", "description": "Pre-Proto-Germanic"}'
curl -X POST http://localhost:5050/api/stages -d '{"name": "EarlyPGmc", "description": "Early Proto-Germanic"}'
curl -X POST http://localhost:5050/api/stages -d '{"name": "LatePGmc", "description": "Late Proto-Germanic"}'
```
(all with `-H "Content-Type: application/json"`)

**Step 2 — create one Law per transition**
```bash
curl -X POST http://localhost:5050/api/laws -d '{
  "name": "Grimm'\''s Law",
  "description": "PIE stop shift",
  "source_stage": "PIE",
  "target_stage": "PreGmc"
}'
curl -X POST http://localhost:5050/api/laws -d '{
  "name": "PrePGmc to EarlyPGmc",
  "description": "vowel/consonant cleanup",
  "source_stage": "PreGmc",
  "target_stage": "EarlyPGmc"
}'
curl -X POST http://localhost:5050/api/laws -d '{
  "name": "EarlyPGmc to LatePGmc",
  "description": "nasal vowel developments",
  "source_stage": "EarlyPGmc",
  "target_stage": "LatePGmc"
}'
```
Each call returns the new Law's `id` — note them down, you'll need them for
Step 3.

**Step 3 — add rules to each Law**, using the pattern from section 4, one
`POST /api/rules` call per rule, with `orderInLaw` set to its position
within that Law and `lawId` set to the Law it belongs to. Where a rule from
one Law needs to run before a specific rule in a later Law, add a
`/api/rules/precedence` edge between their ids as in section 4.

**Step 4 — sanity-check the graph**
```bash
curl http://localhost:5050/api/graph
```
This returns the full `{nodes, edges}` structure (Stages, Laws, Rules,
TRANSITIONS/BELONGS/PRECEDES edges) ready to feed into Cytoscape.js or
vis.js for the structural visualisation.

**Step 5 — evolve through it**
Use the chaining approach from section 3 — one `/api/evolve` call per
Stage, `startStage` set to `PIE`, then `PreGmc`, then `EarlyPGmc`, etc.,
carrying the `final` word forward each time.

---

## 6. API quick reference

| Method | Endpoint                 | Purpose                                   |
|--------|---------------------------|--------------------------------------------|
| GET    | `/api/health`             | Check DB connectivity                      |
| GET    | `/api/stages`              | List all stages                            |
| POST   | `/api/stages`              | Create a stage `{name, description}`       |
| POST   | `/api/laws`                | Create a law `{name, description, source_stage, target_stage}` |
| GET    | `/api/laws/<stage_name>`   | List laws whose source stage is this stage |
| POST   | `/api/rules`                | Create a rule `{fromPattern, toReplacement, orderInLaw, lawId, sourceStage, targetStage}` |
| GET    | `/api/rules?lawId=<id>`    | List rules for a law, ordered              |
| POST   | `/api/rules/precedence`    | Add exception edge `{ruleAId, ruleBId}`    |
| POST   | `/api/evolve`               | Evolve a word `{word, startStage}` → `{original, final, steps}` |
| GET    | `/api/graph`                | Full graph as `{nodes, edges}` for visualisation |
