The goal of this project is to create a framework of phonolinguistic evolution of a word.
phonetic evolution goes from specific patter n a proto indo european word and evolves in certain direction following a set of temporal rule: this mean a pattern evolves in another fonetic pattern and then in another etc.
as an example this regexp

ḱ												> "k";		ǵ(ʰ)?											> "g";

i need to identify:
- how ti catalogue and map this regexp evolution in a graph database that i can host locally (since there are this dependency defined by the ">"), to be then used as transformation engine. each graph will repesent a "law" and each law contains multiple rules that are applied sequentially. Exists also cases where a single rule of another law should be applied before another one. in this case i need to track this exception.
- i need to have a simple graphical way of showing this evolution both on rule, and example. potentially even for target world in the future.
- have a way to input a word and get it's evolution.

---

x# Framework for Phonolinguistic Evolution: System Design

## 1. Overview

The goal is to build a framework that manages and applies **phonetic evolution rules** from a proto-language (e.g., Proto‑Indo‑European) to its descendants (e.g., Proto‑Germanic). Rules are expressed as regular expression replacements and are organised into **laws** – groups of rules applied in a specific order. The system must handle:

- **Sequential application** of rules within a law.
- **Exceptions** where a rule from one law must be applied before a rule from another law (cross‑law dependencies).
- **Visualisation** of the evolution graph (laws, rules, stages) and of the transformation of a sample word.
- **Input** of a word from a given stage and computation of its evolved form.
- **Backend** for rule management (CRUD) and for applying the evolution.

We propose a graph‑based storage (Neo4j) to naturally represent dependencies and ordering, coupled with a Python backend (Flask) and a lightweight frontend for visualisation.

---

## 2. Data Model (Graph Database)

### Core Entities

- **`Stage`** – a linguistic period (e.g., `PIE`, `PGmc`, `OldEnglish`).  
  Properties: `name`, `description`.

- **`Law`** – a named set of rules (e.g., “Grimm’s Law”, “Verner’s Law”).  
  Properties: `name`, `description`, `sourceStage`, `targetStage` (the overall transition).

- **`Rule`** – a single phonetic change, expressed as a regex pattern and its replacement.  
  Properties:  
  - `fromPattern` (string, the regex to match)  
  - `toReplacement` (string, the replacement)  
  - `orderInLaw` (integer, position within its law)  
  - `lawId` (reference to the owning law)  
  - `sourceStage`, `targetStage` (the stage before/after this rule) – usually inherited from the law.

- **Relationships**:

  - `BELONGS_TO` – between `Rule` and `Law`.
  - `PRECEDES` – between two `Rule` nodes (explicit ordering that overrides the natural `orderInLaw`).  
    This handles cross‑law exceptions: *“rule A of law X must be applied before rule B of law Y”*.
  - `TRANSITIONS` – between `Stage` nodes, indicating that a set of laws/rules moves from one stage to another.
  - `APPLIES_TO` – (optional) to mark that a rule is only applicable in certain environments (could be encoded directly in the regex).

### Graph Schema (Mermaid)

```mermaid
graph LR
    subgraph Stages
        S1[Stage: PIE]
        S2[Stage: PGmc]
        S3[Stage: OldEnglish]
    end

    subgraph Laws
        L1[Law: Grimm's Law]
        L2[Law: Verner's Law]
        L3[Law: i-Mutation]
    end

    subgraph Rules
        R1[Rule: ḱ → k]
        R2[Rule: ǵ(ʰ)? → g]
        R3[Rule: p → f]
        R4[Rule: t → θ]
        R5[Rule: …]
    end

    L1 -- BELONGS_TO --> R1
    L1 -- BELONGS_TO --> R2
    L2 -- BELONGS_TO --> R3
    L3 -- BELONGS_TO --> R4

    R1 -- PRECEDES --> R3   %% exception: Grimm's rule 1 before Verner's rule

    L1 -- sourceStage --> S1
    L1 -- targetStage --> S2
    L2 -- sourceStage --> S2
    L2 -- targetStage --> S2
    L3 -- sourceStage --> S2
    L3 -- targetStage --> S3

    S1 -- TRANSITIONS --> S2
    S2 -- TRANSITIONS --> S3
````

### Why a Graph?

Dependencies are first‑class citizens – explicit PRECEDES edges model exceptions without breaking the hierarchical law structure.
Traversal is natural: given a starting stage, we can find all applicable laws and rules, order them by topological sorting of PRECEDES and orderInLaw, and apply them sequentially.
Visualisation can directly render the graph, showing how rules connect stages.
3. Rule Application Engine

The engine takes an input word (string) and a starting Stage, and returns the transformed word after all applicable rules have been applied in the correct order.

Steps

Collect all rules that are reachable from the starting stage via TRANSITIONS and BELONGS_TO edges.
(i.e., all rules belonging to laws that target subsequent stages).
Build a directed graph of rule ordering:

Within a law, the natural order is given by orderInLaw.
Add explicit PRECEDES edges between rules (these override natural ordering).
Perform a topological sort to obtain the total order of rule application.
Apply each rule to the current word using Python’s re.sub(pattern, replacement, word).
The engine should support:

Capturing groups and backreferences in the replacement (standard regex).
Optional flags (e.g., case‑insensitive) stored per rule.
Repeated applications? Usually each rule is applied once, but some rules may apply iteratively (e.g., until no match). We can store a repeat flag.
Return the final word and a log of intermediate steps (useful for visualisation).
Example Flow

Input: *ḱm̥tóm (PIE)
Stage: PIE
Applicable laws: Grimm’s Law (PIE→PGmc), then Verner’s Law (PGmc→PGmc), etc.
After topological sort, rules are applied in the correct sequence, producing the PGmc form.
4. Visualisation

We require two types of visualisation:

A. Evolution Graph (Structural)

Show stages, laws, and rules as nodes, with edges indicating belonging, transitions, and precedence.
Highlight the active path for a given input word.
Use a JavaScript library like Cytoscape.js or vis.js to render interactive graphs.
B. Word Evolution Timeline (Example)

Display the input word and its step‑by‑step transformation after each rule application.
Could be shown as a vertical sequence of boxes or a horizontal timeline, with arrows showing the rule applied.
The backend can return the list of intermediate forms; the frontend renders them.
5. Backend API (REST)

We propose a Flask (Python) backend that:

Connects to Neo4j (using the neo4j driver).
Exposes endpoints for:

Stage management: /stages (GET, POST, PUT, DELETE)
Law management: /laws (with nested rules)
Rule management: /rules (with pattern, replacement, law, order, exceptions)
Evolution computation: POST /evolve with body { "word": "ḱm̥tóm", "startStage": "PIE" }
Returns the final form and the intermediate steps.
Graph data for visualisation: /graph that returns nodes and edges in JSON (to feed Cytoscape).

````
{
  "original": "ḱm̥tóm",
  "final": "hunt?",
  "steps": [
    { "rule": "ḱ → k", "law": "Grimm's Law", "intermediate": "km̥tóm" },
    { "rule": "m̥ → un", "law": "…", "intermediate": "kuntóm" },
    ...
  ]
}
````

## 6. Implementation Plan (High‑Level)

Database Setup

Install Neo4j (Community Edition) locally.
Define the schema with indexes on Rule.fromPattern, Stage.name, Law.name.
Backend (Python + Flask)

Create models (using the Neo4j OGM or raw Cypher queries).
Implement the rule collection and topological sort logic.
Implement the regex application with proper error handling (invalid regexes, etc.).
Expose REST endpoints.
Frontend

Simple HTML page with JavaScript using Cytoscape.js for the graph and a custom panel for word input and step‑by‑step display.
Use AJAX calls to the backend.
Rule Input/Editing

Provide forms for adding/editing stages, laws, and rules.
Allow setting orderInLaw and adding PRECEDES exceptions via a visual editor or a dropdown.
Testing

Create a set of test rules for a known evolution (e.g., PIE→PGmc) to validate the engine.

## 7. Future Enhancements

Environment‑sensitive rules: allow rules to specify a context (e.g., before/after certain sounds) using full regex lookarounds – already possible with regex.
Multiple parallel pathways: allow branching evolutions (e.g., different dialects).
Probabilistic rules: assign weights to alternative outcomes.
Automatic rule extraction from cognate sets (research‑level).

## 8. Conclusion

This design leverages the expressiveness of a graph database to model the complex dependencies of phonological evolution, while providing a clean API and visualisation layer. The use of Neo4j and Flask makes it feasible to implement locally with minimal overhead, and the modular architecture allows future extensions. The proposed system meets all the stated requirements: rule management, exception handling, step‑by‑step evolution, and graphical display.