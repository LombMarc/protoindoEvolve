# evolution.py
import re
from db import conn
from neo4j.exceptions import Neo4jError

def get_applicable_rules(start_stage_name):
    """
    Fetch all rules reachable from the given start stage, 
    including their orderInLaw and explicit PRECEDES edges.
    """
    with conn.get_session() as session:
        result = session.run(
            """
            // Find all rules that are downstream from the start stage
            MATCH path = (start:Stage {name: $stage})-[:TRANSITIONS_TO*]->(target:Stage)
            MATCH (r:Rule)-[:SOURCE_STAGE]->(start)
            MATCH (r)-[:TARGET_STAGE]->(target)
            OPTIONAL MATCH (r)-[:BELONGS_TO]->(l:Law)
            OPTIONAL MATCH (r)-[:PRECEDES]->(following:Rule)
            RETURN 
                elementId(r) AS id,
                r.fromPattern AS fromPattern,
                r.toReplacement AS toReplacement,
                r.orderInLaw AS orderInLaw,
                elementId(following) AS followsId,
                l.name AS lawName
            """,
            stage=start_stage_name
        )
        records = list(result)
    
    # Build a dict for rules
    rules_map = {}
    for rec in records:
        rid = rec["id"]
        if rid not in rules_map:
            rules_map[rid] = {
                "id": rid,
                "fromPattern": rec["fromPattern"],
                "toReplacement": rec["toReplacement"],
                "orderInLaw": rec["orderInLaw"],
                "lawName": rec["lawName"],
                "follows": []  # rules that this rule must PRECEDE
            }
        if rec["followsId"]:
            rules_map[rid]["follows"].append(rec["followsId"])
    
    return list(rules_map.values())

def topological_sort(rules):
    """
    Sort rules by orderInLaw first, then apply explicit PRECEDES constraints.
    Returns a list of rule dicts in application order.
    """
    # Build adjacency for precedence (A must come before B)
    graph = {r["id"]: [] for r in rules}
    in_degree = {r["id"]: 0 for r in rules}
    
    # Add natural order edges (orderInLaw)
    # We'll sort by orderInLaw first, but precedence can override.
    # To make Kahn's algorithm work, we seed it with all rules.
    # First, add explicit precedence edges.
    for r in rules:
        for follows_id in r["follows"]:
            if follows_id in graph:
                graph[r["id"]].append(follows_id)
                in_degree[follows_id] += 1
    
    # Kahn's algorithm
    # Initial queue: nodes with in_degree 0, sorted by orderInLaw
    from collections import deque
    queue = deque(
        sorted(
            [r for r in rules if in_degree[r["id"]] == 0],
            key=lambda x: x["orderInLaw"]
        )
    )
    
    sorted_rules = []
    while queue:
        current = queue.popleft()
        sorted_rules.append(current)
        for neighbor_id in graph[current["id"]]:
            in_degree[neighbor_id] -= 1
            if in_degree[neighbor_id] == 0:
                # Find the neighbor rule object
                neighbor = next(r for r in rules if r["id"] == neighbor_id)
                queue.append(neighbor)
        # Re-sort queue to maintain orderInLaw among newly added
        queue = deque(sorted(queue, key=lambda x: x["orderInLaw"]))
    
    return sorted_rules

def evolve_word(word, start_stage_name):
    """
    Apply all rules from the given start stage in correct order.
    Returns a dict with original, final, and intermediate steps.
    """
    rules_data = get_applicable_rules(start_stage_name)
    if not rules_data:
        return {
            "original": word,
            "final": word,
            "steps": [],
            "message": "No applicable rules found for this stage."
        }
    
    ordered_rules = topological_sort(rules_data)
    
    current = word
    steps = []
    for rule in ordered_rules:
        pattern = rule["fromPattern"]
        replacement = rule["toReplacement"]
        new_word = re.sub(pattern, replacement, current)
        if new_word != current:  # Only record if change happened
            steps.append({
                "rule": f"{pattern} → {replacement}",
                "law": rule["lawName"],
                "intermediate": new_word
            })
            current = new_word
        else:
            # Still record the attempt (useful for debugging, optional)
            steps.append({
                "rule": f"{pattern} → {replacement} (no match)",
                "law": rule["lawName"],
                "intermediate": current
            })
    
    return {
        "original": word,
        "final": current,
        "steps": steps
    }