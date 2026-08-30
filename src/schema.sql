-- schema.sql
-- Relational equivalent of the Neo4j graph model.
-- Stage(:TRANSITIONS_TO) -> laws.source_stage_id / laws.target_stage_id
-- Law-[:BELONGS_TO]-Rule -> rules.law_id
-- Rule-[:PRECEDES]->Rule -> rule_precedence (rule_a_id precedes rule_b_id)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT UNIQUE NOT NULL,
    description TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS laws (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    description      TEXT DEFAULT '',
    source_stage_id  INTEGER NOT NULL REFERENCES stages(id),
    target_stage_id  INTEGER NOT NULL REFERENCES stages(id)
);

CREATE TABLE IF NOT EXISTS rules (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    from_pattern     TEXT NOT NULL,
    to_replacement   TEXT NOT NULL,
    order_in_law     INTEGER NOT NULL,
    law_id           INTEGER NOT NULL REFERENCES laws(id),
    source_stage_id  INTEGER NOT NULL REFERENCES stages(id),
    target_stage_id  INTEGER NOT NULL REFERENCES stages(id)
);

-- rule_a_id MUST be applied before rule_b_id (explicit exception ordering)
CREATE TABLE IF NOT EXISTS rule_precedence (
    rule_a_id INTEGER NOT NULL REFERENCES rules(id),
    rule_b_id INTEGER NOT NULL REFERENCES rules(id),
    PRIMARY KEY (rule_a_id, rule_b_id)
);

CREATE INDEX IF NOT EXISTS idx_rules_law           ON rules(law_id);
CREATE INDEX IF NOT EXISTS idx_rules_source_stage  ON rules(source_stage_id);
CREATE INDEX IF NOT EXISTS idx_rules_target_stage  ON rules(target_stage_id);
CREATE INDEX IF NOT EXISTS idx_laws_source_stage   ON laws(source_stage_id);
CREATE INDEX IF NOT EXISTS idx_laws_target_stage   ON laws(target_stage_id);