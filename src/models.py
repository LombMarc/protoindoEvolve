# models.py
from db import conn

# -------- STAGES --------
def create_stage(name, description=""):
    with conn.get_session() as session:
        result = session.run(
            """
            CREATE (s:Stage {name: $name, description: $description})
            RETURN elementId(s) AS id, s.name AS name, s.description AS description
            """,
            name=name, description=description
        )
        return result.single().data()

def get_all_stages():
    with conn.get_session() as session:
        result = session.run(
            "MATCH (s:Stage) RETURN elementId(s) AS id, s.name AS name, s.description AS description"
        )
        return [record.data() for record in result]

def get_stage_by_name(name):
    with conn.get_session() as session:
        result = session.run(
            "MATCH (s:Stage {name: $name}) RETURN elementId(s) AS id, s.name AS name, s.description AS description",
            name=name
        )
        record = result.single()
        return record.data() if record else None

# -------- LAWS --------
def create_law(name, description, source_stage_name, target_stage_name):
    with conn.get_session() as session:
        # First, find the stage nodes to link them
        result = session.run(
            """
            MATCH (source:Stage {name: $source})
            MATCH (target:Stage {name: $target})
            CREATE (l:Law {name: $name, description: $description})
            CREATE (l)-[:SOURCE_STAGE]->(source)
            CREATE (l)-[:TARGET_STAGE]->(target)
            CREATE (source)-[:TRANSITIONS_TO {law: $name}]->(target)
            RETURN elementId(l) AS id, l.name AS name
            """,
            name=name,
            description=description,
            source=source_stage_name,
            target=target_stage_name
        )
        return result.single().data()

def get_laws_by_stage(stage_name):
    with conn.get_session() as session:
        result = session.run(
            """
            MATCH (l:Law)-[:SOURCE_STAGE]->(s:Stage {name: $stage})
            RETURN elementId(l) AS id, l.name AS name, l.description AS description
            """,
            stage=stage_name
        )
        return [record.data() for record in result]

# -------- RULES --------
def create_rule(from_pattern, to_replacement, order_in_law, law_id, source_stage_name, target_stage_name):
    """
    law_id must be the elementId of the Law node (string).
    """
    with conn.get_session() as session:
        result = session.run(
            """
            MATCH (l:Law) WHERE elementId(l) = $law_id
            MATCH (source:Stage {name: $source})
            MATCH (target:Stage {name: $target})
            CREATE (r:Rule {
                fromPattern: $from_,
                toReplacement: $to,
                orderInLaw: $order
            })
            CREATE (r)-[:BELONGS_TO]->(l)
            CREATE (r)-[:SOURCE_STAGE]->(source)
            CREATE (r)-[:TARGET_STAGE]->(target)
            RETURN elementId(r) AS id, r.fromPattern AS from_, r.toReplacement AS to
            """,
            law_id=law_id,
            from_=from_pattern,
            to=to_replacement,
            order=order_in_law,
            source=source_stage_name,
            target=target_stage_name
        )
        return result.single().data()

def add_precedence(rule_a_id, rule_b_id):
    """
    Creates a PRECEDES edge: rule_a MUST be applied before rule_b.
    Both ids are elementId strings.
    """
    with conn.get_session() as session:
        result = session.run(
            """
            MATCH (a:Rule) WHERE elementId(a) = $id_a
            MATCH (b:Rule) WHERE elementId(b) = $id_b
            CREATE (a)-[:PRECEDES]->(b)
            RETURN elementId(a) AS from, elementId(b) AS to
            """,
            id_a=rule_a_id,
            id_b=rule_b_id
        )
        return result.single().data()

def get_rules_by_law(law_id):
    with conn.get_session() as session:
        result = session.run(
            """
            MATCH (r:Rule)-[:BELONGS_TO]->(l:Law) WHERE elementId(l) = $law_id
            RETURN elementId(r) AS id, r.fromPattern AS fromPattern, 
                   r.toReplacement AS toReplacement, r.orderInLaw AS orderInLaw
            ORDER BY r.orderInLaw
            """,
            law_id=law_id
        )
        return [record.data() for record in result]