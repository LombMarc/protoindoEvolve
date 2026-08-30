# evolution_sqlite.py
from collections import deque

# IMPORTANT: several of the rule patterns in this project rely on features
# that Python's built-in `re` module does NOT support: \K, variable-length
# lookbehind (e.g. (?<=[^aáeéioóu])), and some other PCRE-isms. The
# third-party `regex` package (pip install regex) supports all of these
# and is a drop-in replacement for `re`. Fall back to `re` only if it's
# not installed, so this file still imports, but patterns using \K or
# variable-length lookbehind will raise at match time under stdlib `re`.
try:
    import regex as re
except ImportError:  # pragma: no cover
    import re

from db_sqlite import conn


def _get_reachable_stage_ids(session, start_stage_id):
    """
    Walk laws.source_stage_id -> target_stage_id starting from start_stage_id,
    mirroring the Cypher (:TRANSITIONS_TO*) path match. Includes the start
    stage itself (zero-length path).
    """
    reachable = {start_stage_id}
    frontier = deque([start_stage_id])
    while frontier:
        current = frontier.popleft()
        result = session.run(
            "SELECT DISTINCT target_stage_id AS tid FROM laws WHERE source_stage_id = :sid",
            sid=current,
        )
        for row in result:
            tid = row["tid"]
            if tid not in reachable:
                reachable.add(tid)
                frontier.append(tid)
    return reachable


def get_applicable_rules(start_stage_name):
    with conn.get_session() as session:
        stage_row = session.run(
            "SELECT id FROM stages WHERE name = :name", name=start_stage_name
        ).single()
        if not stage_row:
            return []
        start_id = stage_row["id"]

        reachable_ids = _get_reachable_stage_ids(session, start_id)

        result = session.run(
            """
            SELECT r.id AS id, r.from_pattern AS fromPattern, r.to_replacement AS toReplacement,
                   r.order_in_law AS orderInLaw, r.target_stage_id AS targetStageId,
                   l.name AS lawName
            FROM rules r
            LEFT JOIN laws l ON r.law_id = l.id
            WHERE r.source_stage_id = :start_id
            """,
            start_id=start_id,
        )
        rows = [r.data() for r in result]
        applicable = [row for row in rows if row["targetStageId"] in reachable_ids]

        # Attach explicit PRECEDES edges: rule ids that must come AFTER this one
        for row in applicable:
            follows = session.run(
                "SELECT rule_b_id AS rid FROM rule_precedence WHERE rule_a_id = :rid",
                rid=row["id"],
            )
            row["follows"] = [f["rid"] for f in follows]

        return applicable


def topological_sort(rules):
    """
    Sort rules by orderInLaw first, then apply explicit PRECEDES constraints.
    Identical logic to the Neo4j version's Kahn's-algorithm implementation.
    """
    graph = {r["id"]: [] for r in rules}
    in_degree = {r["id"]: 0 for r in rules}

    for r in rules:
        for follows_id in r["follows"]:
            if follows_id in graph:
                graph[r["id"]].append(follows_id)
                in_degree[follows_id] += 1

    queue = deque(
        sorted(
            [r for r in rules if in_degree[r["id"]] == 0],
            key=lambda x: x["orderInLaw"],
        )
    )

    sorted_rules = []
    while queue:
        current = queue.popleft()
        sorted_rules.append(current)
        for neighbor_id in graph[current["id"]]:
            in_degree[neighbor_id] -= 1
            if in_degree[neighbor_id] == 0:
                neighbor = next(r for r in rules if r["id"] == neighbor_id)
                queue.append(neighbor)
        queue = deque(sorted(queue, key=lambda x: x["orderInLaw"]))

    return sorted_rules


def evolve_word(word, start_stage_name):
    rules_data = get_applicable_rules(start_stage_name)
    if not rules_data:
        return {
            "original": word,
            "final": word,
            "steps": [],
            "message": "No applicable rules found for this stage.",
        }

    ordered_rules = topological_sort(rules_data)

    current = word
    steps = []
    for rule in ordered_rules:
        pattern = rule["fromPattern"]
        replacement = rule["toReplacement"]
        new_word = re.sub(pattern, replacement, current)
        if new_word != current:
            steps.append({
                "rule": f"{pattern} → {replacement}",
                "law": rule["lawName"],
                "intermediate": new_word,
            })
            current = new_word
        else:
            steps.append({
                "rule": f"{pattern} → {replacement} (no match)",
                "law": rule["lawName"],
                "intermediate": current,
            })

    return {
        "original": word,
        "final": current,
        "steps": steps,
    }