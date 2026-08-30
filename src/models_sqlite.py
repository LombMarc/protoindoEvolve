# models_sqlite.py
from db_sqlite import conn


# -------- STAGES --------
def create_stage(name, description=""):
    with conn.get_session() as session:
        result = session.run(
            """
            INSERT INTO stages (name, description)
            VALUES (:name, :description)
            RETURNING id, name, description
            """,
            name=name, description=description,
        )
        return result.single().data()


def get_all_stages():
    with conn.get_session() as session:
        result = session.run("SELECT id, name, description FROM stages")
        return [r.data() for r in result]


def get_stage_by_name(name):
    with conn.get_session() as session:
        result = session.run(
            "SELECT id, name, description FROM stages WHERE name = :name",
            name=name,
        )
        record = result.single()
        return record.data() if record else None


# -------- LAWS --------
def create_law(name, description, source_stage_name, target_stage_name):
    with conn.get_session() as session:
        source = session.run(
            "SELECT id FROM stages WHERE name = :name", name=source_stage_name
        ).single()
        target = session.run(
            "SELECT id FROM stages WHERE name = :name", name=target_stage_name
        ).single()
        if not source or not target:
            raise ValueError("Source or target stage not found")

        result = session.run(
            """
            INSERT INTO laws (name, description, source_stage_id, target_stage_id)
            VALUES (:name, :description, :source_id, :target_id)
            RETURNING id, name
            """,
            name=name, description=description,
            source_id=source["id"], target_id=target["id"],
        )
        return result.single().data()


def get_laws_by_stage(stage_name):
    with conn.get_session() as session:
        result = session.run(
            """
            SELECT l.id AS id, l.name AS name, l.description AS description
            FROM laws l
            JOIN stages s ON l.source_stage_id = s.id
            WHERE s.name = :stage
            """,
            stage=stage_name,
        )
        return [r.data() for r in result]


# -------- RULES --------
def create_rule(from_pattern, to_replacement, order_in_law, law_id, source_stage_name, target_stage_name):
    with conn.get_session() as session:
        source = session.run(
            "SELECT id FROM stages WHERE name = :name", name=source_stage_name
        ).single()
        target = session.run(
            "SELECT id FROM stages WHERE name = :name", name=target_stage_name
        ).single()
        if not source or not target:
            raise ValueError("Source or target stage not found")

        result = session.run(
            """
            INSERT INTO rules (from_pattern, to_replacement, order_in_law, law_id, source_stage_id, target_stage_id)
            VALUES (:from_, :to, :order, :law_id, :source_id, :target_id)
            RETURNING id, from_pattern AS from_, to_replacement AS "to"
            """,
            from_=from_pattern, to=to_replacement, order=order_in_law,
            law_id=int(law_id), source_id=source["id"], target_id=target["id"],
        )
        return result.single().data()


def add_precedence(rule_a_id, rule_b_id):
    with conn.get_session() as session:
        session.run(
            """
            INSERT OR IGNORE INTO rule_precedence (rule_a_id, rule_b_id)
            VALUES (:a, :b)
            """,
            a=int(rule_a_id), b=int(rule_b_id),
        )
        return {"from": rule_a_id, "to": rule_b_id}


def get_rules_by_law(law_id):
    with conn.get_session() as session:
        result = session.run(
            """
            SELECT id, from_pattern AS fromPattern, to_replacement AS toReplacement, order_in_law AS orderInLaw
            FROM rules
            WHERE law_id = :law_id
            ORDER BY order_in_law
            """,
            law_id=int(law_id),
        )
        return [r.data() for r in result]