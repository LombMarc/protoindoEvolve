# app.py
import os
from flask import Flask, request, jsonify, render_template
from rule_import import parse_rules_text, import_segments

# -------- Backend selection --------
# DB_BACKEND=sqlite (default) or DB_BACKEND=neo4j
BACKEND = os.getenv("DB_BACKEND", "sqlite").lower()

if BACKEND == "neo4j":
    from db import conn
    import models
    import evolution
else:
    from db_sqlite import conn
    import models_sqlite as models
    import evolution_sqlite as evolution

app = Flask(__name__)

# -------- Serve Frontend --------
@app.route("/")
def index():
    return render_template("index.html")

# -------- Health check --------
@app.route("/api/health")
def health():
    try:
        with conn.get_session() as session:
            session.run("RETURN 1" if BACKEND == "neo4j" else "SELECT 1")
        return jsonify({"status": f"Connected ({BACKEND})"}), 200
    except Exception as e:
        return jsonify({"status": "Error", "message": str(e)}), 500

# -------- Stages --------
@app.route("/api/stages", methods=["GET"])
def list_stages():
    return jsonify(models.get_all_stages()), 200

@app.route("/api/stages", methods=["POST"])
def add_stage():
    data = request.json
    name = data.get("name")
    description = data.get("description", "")
    if not name:
        return jsonify({"error": "Missing 'name'"}), 400
    try:
        return jsonify(models.create_stage(name, description)), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -------- Laws --------
@app.route("/api/laws", methods=["POST"])
def add_law():
    data = request.json
    name = data.get("name")
    description = data.get("description", "")
    source = data.get("source_stage")
    target = data.get("target_stage")
    if not name or not source or not target:
        return jsonify({"error": "Missing required fields"}), 400
    try:
        return jsonify(models.create_law(name, description, source, target)), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/laws/<stage_name>", methods=["GET"])
def get_laws_for_stage(stage_name):
    return jsonify(models.get_laws_by_stage(stage_name)), 200

# -------- Rules --------
@app.route("/api/rules", methods=["POST"])
def add_rule():
    data = request.json
    required = ["fromPattern", "toReplacement", "orderInLaw", "lawId", "sourceStage", "targetStage"]
    if not all(k in data for k in required):
        return jsonify({"error": f"Missing required fields: {required}"}), 400
    try:
        rule = models.create_rule(
            data["fromPattern"],
            data["toReplacement"],
            int(data["orderInLaw"]),
            data["lawId"],
            data["sourceStage"],
            data["targetStage"],
        )
        return jsonify(rule), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/rules", methods=["GET"])
def get_rules():
    law_id = request.args.get("lawId")
    if not law_id:
        return jsonify({"error": "Missing lawId"}), 400
    return jsonify(models.get_rules_by_law(law_id)), 200

@app.route("/api/rules/precedence", methods=["POST"])
def add_precedence():
    data = request.json
    rule_a = data.get("ruleAId")
    rule_b = data.get("ruleBId")
    if not rule_a or not rule_b:
        return jsonify({"error": "Missing ruleAId or ruleBId"}), 400
    try:
        return jsonify(models.add_precedence(rule_a, rule_b)), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -------- Evolution --------
@app.route("/api/evolve", methods=["POST"])
def evolve():
    data = request.json
    word = data.get("word")
    start_stage = data.get("startStage")
    if not word or not start_stage:
        return jsonify({"error": "Missing 'word' or 'startStage'"}), 400
    try:
        return jsonify(evolution.evolve_word(word, start_stage)), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -------- Graph data (for Cytoscape) --------
@app.route("/api/graph")
def get_graph():
    if BACKEND == "neo4j":
        return _get_graph_neo4j()
    return _get_graph_sqlite()

def _get_graph_neo4j():
    with conn.get_session() as session:
        result = session.run(
            """
            MATCH (s:Stage)
            OPTIONAL MATCH (s)-[t:TRANSITIONS_TO]->(target:Stage)
            OPTIONAL MATCH (l:Law)-[:SOURCE_STAGE]->(s)
            OPTIONAL MATCH (r:Rule)-[:BELONGS_TO]->(l)
            OPTIONAL MATCH (r)-[:PRECEDES]->(next:Rule)
            RETURN
                elementId(s) AS stageId, s.name AS stageName,
                elementId(target) AS targetId, target.name AS targetName,
                elementId(l) AS lawId, l.name AS lawName,
                elementId(r) AS ruleId, r.fromPattern AS from, r.toReplacement AS to,
                elementId(next) AS nextId
            """
        )
        records = list(result)

    nodes, edges = set(), set()
    for rec in records:
        if rec["stageId"]:
            nodes.add(("Stage", rec["stageId"], rec["stageName"]))
        if rec["targetId"]:
            nodes.add(("Stage", rec["targetId"], rec["targetName"]))
            edges.add((rec["stageId"], rec["targetId"], "TRANSITIONS"))
        if rec["lawId"]:
            nodes.add(("Law", rec["lawId"], rec["lawName"]))
            if rec["stageId"]:
                edges.add((rec["lawId"], rec["stageId"], "SOURCE"))
        if rec["ruleId"]:
            nodes.add(("Rule", rec["ruleId"], f"{rec['from']}→{rec['to']}"))
            if rec["lawId"]:
                edges.add((rec["ruleId"], rec["lawId"], "BELONGS"))
            if rec["nextId"]:
                edges.add((rec["ruleId"], rec["nextId"], "PRECEDES"))

    return jsonify({
        "nodes": [{"id": n[1], "label": n[2], "group": n[0]} for n in nodes],
        "edges": [{"source": e[0], "target": e[1], "label": e[2]} for e in edges],
    })

def _get_graph_sqlite():
    nodes, edges = {}, set()
    with conn.get_session() as session:
        stages = list(session.run("SELECT id, name FROM stages"))
        for s in stages:
            nodes[f"stage-{s['id']}"] = {"id": f"stage-{s['id']}", "label": s["name"], "group": "Stage"}

        laws = list(session.run("SELECT id, name, source_stage_id, target_stage_id FROM laws"))
        for l in laws:
            nodes[f"law-{l['id']}"] = {"id": f"law-{l['id']}", "label": l["name"], "group": "Law"}
            edges.add((f"stage-{l['source_stage_id']}", f"stage-{l['target_stage_id']}", "TRANSITIONS"))
            edges.add((f"law-{l['id']}", f"stage-{l['source_stage_id']}", "SOURCE"))

        rules = list(session.run("SELECT id, from_pattern, to_replacement, law_id FROM rules"))
        for r in rules:
            label = f"{r['from_pattern']}→{r['to_replacement']}"
            nodes[f"rule-{r['id']}"] = {"id": f"rule-{r['id']}", "label": label, "group": "Rule"}
            edges.add((f"rule-{r['id']}", f"law-{r['law_id']}", "BELONGS"))

        precedence = list(session.run("SELECT rule_a_id, rule_b_id FROM rule_precedence"))
        for p in precedence:
            edges.add((f"rule-{p['rule_a_id']}", f"rule-{p['rule_b_id']}", "PRECEDES"))

    return jsonify({
        "nodes": list(nodes.values()),
        "edges": [{"source": e[0], "target": e[1], "label": e[2]} for e in edges],
    })

# -------- Docs (rendered in the FE Docs tab) --------
DOCS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "usage-guide.md")

@app.route("/api/docs")
def get_docs():
    try:
        with open(DOCS_PATH, "r", encoding="utf-8") as f:
            return f.read(), 200, {"Content-Type": "text/markdown; charset=utf-8"}
    except FileNotFoundError:
        return jsonify({"error": "docs/usage-guide.md not found"}), 404

# -------- Bulk import from a rules .txt file --------
@app.route("/api/import", methods=["POST"])
def import_rules():
    if "file" not in request.files:
        return jsonify({"error": "Missing 'file'"}), 400
    initial_stage = request.form.get("initialStage", "PIE")
    try:
        text = request.files["file"].read().decode("utf-8")
        segments = parse_rules_text(text, initial_source_stage=initial_stage)
        summary = import_segments(models, segments)
        return jsonify(summary), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)