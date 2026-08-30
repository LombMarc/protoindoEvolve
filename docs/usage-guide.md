# Frontend Guide — Phonolinguistic Evolution Web App

This guide covers using the browser UI at `http://localhost:5050/` (the four
tabs: **View Data**, **Add Data**, **Evolve Word**, **Graph**). For raw API
calls / curl, see `docs.md` instead.

## Definitions

| Term          | Meaning in this app                                                        |
|---------------|-------------------------------------------------------------------------------|
| **Stage**     | A point in time for a language, e.g. `PIE`, `PreGmc`, `OldEnglish`. Words belong to a stage; rules move a word from one stage to another. |
| **Law**       | A named group of rules that together move one Stage to another, e.g. "Grimm's Law" (PIE → PreGmc). |
| **Rule**      | One regex find/replace inside a Law (`fromPattern` → `toReplacement`), applied in a set order (`orderInLaw`). |
| **Precedence**| An exception saying "this rule must run before that other rule", even across two different Laws. There's currently no UI for this — it's added via the API directly, see `docs.md` section 4. |

⚠️ **Known UI gap:** the View tab shows Stage and Law *names*, but not their
numeric IDs — and the Add Rule form asks for a numeric **Law ID**. To find a
Law's ID, open your browser's dev tools (right-click the law → Inspect) and
read its `data-id` attribute, or just call `GET /api/laws/<stage_name>` in a
new tab / curl and read `id` from the JSON. Same applies if you ever need a
Rule's ID for a precedence edge.

---

## 1. How to evolve a word

Go to the **🚀 Evolve Word** tab.

1. In the first box, type the word to evolve (e.g. `ḱm̥tóm`).
2. In the second box, type the exact **Stage name** it currently belongs to
   (e.g. `PIE`) — must match a Stage you've already created.
3. Click **Evolve!**

You'll get a card showing:
- Each rule that was attempted, with the Law it belongs to as a badge, and
  the word's state after that rule (rules that didn't match are shown
  greyed out with "(no match)").
- A **Final** result at the bottom.

**Evolving through multiple stages (e.g. all the way from PIE to Old
English):** the Evolve tab only applies rules that start at the exact Stage
name you typed — it won't automatically hop across several Laws in one
click. To go further, take the **Final** word from the result, then repeat
the process with that word and the **next** Stage name in your chain (e.g.
evolve from `PIE` → get result → evolve that result again starting from
`PreGmc` → and so on).

---

## 2. How to add a new stage

Go to the **✏️ Add Data** tab → **Add Stage** card.

1. **Name** — the exact stage identifier you'll reference everywhere else
   (e.g. `PreGmc`). This is case-sensitive and used as the lookup key, so
   keep it short and consistent.
2. **Description** — free text, e.g. "Pre-Proto-Germanic".
3. Click **Create**.

The Stages list on the View tab refreshes automatically.

---

## 3. How to add a new rule

Rules always belong to an existing Law, so create the Law first if you
haven't (see section 4 below).

Go to the **✏️ Add Data** tab → **Add Rule** card:

1. **Regex Pattern** — the `fromPattern`, e.g. `ḱ`.
2. **Replacement** — the `toReplacement`, e.g. `k`.
3. **Order in Law** — a number controlling where this rule falls in the
   sequence relative to other rules in the same Law (lower runs first).
4. **Law ID** — the numeric ID of the Law this rule belongs to (see the
   ⚠️ note above on finding it).
5. **Source Stage** / **Target Stage** — the exact Stage names this
   specific rule moves the word between (usually matching the Law's own
   source/target, but kept separate in case a Law's rules span more than
   one stage internally).
6. Click **Create Rule**.

Go to the **📋 View Data** tab, click the Stage then the Law, to confirm the
rule shows up in the Rules list.

**Note:** cross-Law precedence exceptions (e.g. "this Grimm's Law rule must
run before that Verner's Law rule") aren't supported from the UI yet — use
the `POST /api/rules/precedence` call described in `docs.md`.

---

## 4. How to add a full new language evolution (a chain of stages)

This is really just repeating sections 2 and 3 for each step of the chain,
plus one Law per transition. Example: `PIE → PreGmc → EarlyPGmc → LatePGmc`.

1. **Create every Stage first** (Add Data → Add Stage), one at a time:
   `PIE`, `PreGmc`, `EarlyPGmc`, `LatePGmc`.

2. **Create one Law per transition** (Add Data → Add Law):
   - Name: e.g. "Grimm's Law", Source Stage: `PIE`, Target Stage: `PreGmc`.
   - Name: e.g. "PrePGmc to EarlyPGmc", Source Stage: `PreGmc`, Target
     Stage: `EarlyPGmc`.
   - Name: e.g. "EarlyPGmc to LatePGmc", Source Stage: `EarlyPGmc`, Target
     Stage: `LatePGmc`.

3. **Add the rules for each Law** (Add Data → Add Rule), one at a time, as
   in section 3 — remembering to look up each Law's ID first, and to give
   each rule the right `orderInLaw` so the sequence within that Law is
   correct.

4. **Check your work on the View tab**: click a Stage → see its Laws →
   click a Law → see its Rules, confirming everything landed where you
   expect.

5. **Check the full structure on the Graph tab** — it renders every Stage
   (blue rounded boxes), Law (orange diamonds), and Rule (green ellipses)
   with their connections, which is a fast way to spot a rule attached to
   the wrong Law or stage.

6. **Evolve a word through the whole chain** using the Evolve tab, one
   stage-hop at a time, as described in section 1.