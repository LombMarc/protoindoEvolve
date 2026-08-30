# Usage Guide — Phonolinguistic Evolution Web App

This guide covers using the browser UI (the tabs: **View Data**, **Add
Data**, **Evolve Word**, **Graph**, **Docs**). For raw API calls / curl
examples instead, see `docs.md` in the project root.

## Definitions

| Term          | Meaning in this app                                                        |
|---------------|-----------------------------------------------------------------------------|
| **Stage**     | A point in time for a language, e.g. `PIE`, `PreGmc`, `OldEnglish`. Words belong to a stage; rules move a word from one stage to another. |
| **Law**       | A named group of rules that together move one Stage to another, e.g. "Grimm's Law" (PIE → PreGmc). |
| **Rule**      | One regex find/replace inside a Law (`fromPattern` → `toReplacement`), applied in a set order (`orderInLaw`). |
| **Precedence**| An exception saying "this rule must run before that other rule", even across two different Laws. There's no UI for this yet — added via the API directly, see `docs.md`. |

---

## Rule file format (for the Import Rules File card)

Rule sets can be written as a plain `.txt` file and bulk-imported instead of
entering every stage/law/rule by hand. The format:

```
ḱ                       > "k";    ǵ(ʰ)?      > "g";
m̥                       > "um";
# PrePGmc > EarlyPGmc:
m$                      > "n";    m(?=θ|t|d) > "n";
# EarlyPGmc > LatePGmc:
ɣʷ(?=[^ɑeiu])           > "g";    ɣʷ         > "w";
```

Rules:

- **Each rule** is written as `pattern > "replacement";`.
- **Multiple rules can share one line**, separated by `;`. Whitespace/tabs
  around `>` and `;` are ignored, so you can align columns freely.
- **Replacements** can mix a quoted literal with a bare backreference, e.g.
  `"ą"\2` (literal `ą` followed by capture group 2) or `\1"ːː"` (group 1
  followed by literal `ːː`). These get flattened automatically into a
  regular Python/`regex` replacement string — you don't need to do this
  conversion yourself.
- **`# StageA > StageB:`** on its own line marks the start of a new Law.
  Every rule from that line down to the next such header (or end of file)
  belongs to a Law moving words from `StageA` to `StageB`, applied in the
  order they appear in the file.
- **Rules before the first header** belong to an implicit first Law, whose
  source stage is whatever you set as "Initial Stage" at import time
  (defaults to `PIE`), and whose target stage is inferred from the first
  header's source stage.
- **Any other line starting with `#`** is treated as an ordinary comment
  and ignored.
- **Pattern/replacement syntax** should be valid for the `regex` Python
  package (a superset of stdlib `re`) — it supports `\K`, variable-length
  lookbehind, and backreferences, which many phonological rules need.

Once uploaded (Add Data tab → **Import Rules File**), the app creates any
Stages that don't already exist, one Law per header block, and every rule
inside it — safe to re-upload the same file, since already-imported
stages/laws/rules are detected and skipped rather than duplicated.

---

## How to evolve a word

Go to the **🚀 Evolve Word** tab.

1. Type the word to evolve (e.g. `ḱm̥tóm`).
2. Pick its current **Stage** from the dropdown (e.g. `PIE`) — this only
   lists stages that already exist.
3. Click **Evolve!**

You'll get a card listing each rule that was attempted (with its Law as a
badge, and the word's state after that rule — rules that didn't match are
greyed out with "(no match)"), and a **Final** result at the bottom.

**Evolving through multiple stages:** the Evolve tab only applies rules
attached to the exact Stage you picked — it won't automatically hop across
several Laws in one click. To go further, take the **Final** word, then
repeat the process choosing the next Stage in your chain as the new start
stage.

---

## How to add a new stage

Go to **✏️ Add Data** → **Add Stage**:

1. **Name** — the exact stage identifier used everywhere else (e.g.
   `PreGmc`). Case-sensitive, used as the lookup key.
2. **Description** — free text.
3. Click **Create**. It immediately appears in every Stage dropdown across
   the app.

---

## How to add a new rule

Rules always belong to an existing Law, so create the Law first (Add Data →
Add Law) if you haven't.

Go to **✏️ Add Data** → **Add Rule**:

1. **Source Stage** — pick from the dropdown. This filters the Law dropdown
   below it.
2. **Law** — pick the Law this rule belongs to (only Laws whose source
   stage matches step 1 are shown).
3. **Target Stage** — pick where this specific rule lands.
4. **Regex Pattern** / **Replacement** — the `fromPattern` and
   `toReplacement` (see the format notes above if adapting from a `.txt`
   rule set).
5. **Order in Law** — a number controlling sequence within the Law (lower
   runs first).
6. Click **Create Rule**.

Check the View tab (click the Stage, then the Law) to confirm it landed.

**Note:** cross-Law precedence exceptions aren't supported from the UI yet
— use `POST /api/rules/precedence` as described in `docs.md`.

---

## How to add a full new language evolution (a chain of stages)

Two ways to do this:

**A. Bulk import (fastest):** write your rule set as a `.txt` file using
the format above, with a `# StageA > StageB:` header at each transition,
then use **Import Rules File** on the Add Data tab. One upload creates
every Stage, Law, and Rule in the chain.

**B. Manual, step by step:**

1. **Create every Stage first** (Add Data → Add Stage): e.g. `PIE`,
   `PreGmc`, `EarlyPGmc`, `LatePGmc`.
2. **Create one Law per transition** (Add Data → Add Law), picking Source
   and Target Stage from the dropdowns each time.
3. **Add the rules for each Law** (Add Data → Add Rule) as above, one at a
   time, with the right `orderInLaw`.
4. **Check the View tab** (Stage → Law → Rules) to confirm everything
   landed correctly.
5. **Check the Graph tab** — Stages (blue rounded boxes), Laws (orange
   diamonds), and Rules (green ellipses) are all connected, which is a fast
   way to spot a rule attached to the wrong Law or stage.
6. **Evolve a word through the whole chain**, one stage-hop at a time, as
   described above.