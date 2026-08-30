# rule_import.py
"""
Parses the custom rule-file notation used in e.g. PIEtoPGMCregex.txt:

    ḱ                       > "k";    ǵ(ʰ)?      > "g";
    # PrePGmc > EarlyPGmc:
    m$                      > "n";

- Multiple "pattern > replacement;" rules can share one line, separated by ';'.
- Replacements mix quoted literals and bare backreferences, e.g. "ą"\2 or
  \1"ːː" — convert_replacement() flattens these into a plain Python/`regex`
  replacement string (e.g. "ą\\2", "\\1ːː").
- A '# StageA > StageB:' line marks the start of a new Law: every rule after
  it, up to the next such header (or EOF), belongs to that Law and moves a
  word from StageA to StageB. Rules before the first header belong to a Law
  from `initial_source_stage` to the first header's source stage.
- Any other '#' line is treated as an ordinary comment and ignored.
"""
import re as pyre

RULE_SPLIT_RE = pyre.compile(r';')
ARROW_RE = pyre.compile(r'^(.*?)\s*>\s*(.*)$')
REPL_TOKEN_RE = pyre.compile(r'"([^"]*)"|\\(\d+)')
STAGE_HEADER_RE = pyre.compile(r'^#\s*([^\s>]+)\s*>\s*([^\s:]+)\s*:?\s*$')


def convert_replacement(raw):
    """'"ą"\\2' -> 'ą\\2'; '\\1"ːː"' -> '\\1ːː'; '"k"' -> 'k'; '""' -> ''."""
    parts = []
    for m in REPL_TOKEN_RE.finditer(raw):
        parts.append(m.group(1) if m.group(1) is not None else '\\' + m.group(2))
    return ''.join(parts) if parts else raw.strip().strip('"')


def parse_rules_text(text, initial_source_stage="PIE"):
    """
    Returns a list of segments:
      {"source": str, "target": str, "law_name": str, "rules": [(pattern, replacement), ...]}
    Raises ValueError if the first block's target stage can't be inferred
    (no header found anywhere in the file).
    """
    segments = []
    current_source = initial_source_stage
    current_target = None
    current_law_name = None
    current_rules = []

    def flush():
        if current_rules:
            segments.append({
                "source": current_source,
                "target": current_target,
                "law_name": current_law_name or f"{current_source} to {current_target}",
                "rules": list(current_rules),
            })

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        header = STAGE_HEADER_RE.match(line)
        if header:
            flush()
            current_rules = []
            current_source, current_target = header.group(1), header.group(2)
            current_law_name = f"{current_source} to {current_target}"
            continue

        if line.startswith("#"):
            continue  # ordinary comment

        for chunk in RULE_SPLIT_RE.split(line):
            chunk = chunk.strip()
            if not chunk:
                continue
            m = ARROW_RE.match(chunk)
            if not m:
                continue
            pattern = m.group(1).strip()
            replacement = convert_replacement(m.group(2).strip())
            current_rules.append((pattern, replacement))

    flush()

    # Resolve the implicit first block's target (no header preceded it)
    if segments and segments[0]["target"] is None:
        if len(segments) > 1:
            segments[0]["target"] = segments[1]["source"]
            segments[0]["law_name"] = f"{segments[0]['source']} to {segments[0]['target']}"
        else:
            raise ValueError(
                "Can't infer the target stage for the first block — the file has no "
                "'# StageA > StageB:' header. Pass an explicit target, or add a header."
            )

    return segments


def import_segments(models, segments):
    """
    Idempotently creates stages/laws/rules for the parsed segments using the
    given `models` module (models.py or models_sqlite.py share the same
    function signatures, so this works with either backend). Re-running the
    same file is safe — existing stages/laws/rules are reused, not duplicated.
    """
    existing_stages = {s["name"]: s["id"] for s in models.get_all_stages()}
    stages_before = len(existing_stages)

    def ensure_stage(name):
        if name not in existing_stages:
            stage = models.create_stage(name)
            existing_stages[name] = stage["id"]
        return existing_stages[name]

    summary = {"stages_created": 0, "laws_created": 0, "rules_created": 0, "rules_skipped": 0}

    for seg in segments:
        ensure_stage(seg["source"])
        ensure_stage(seg["target"])

        existing_laws = {l["name"]: l["id"] for l in models.get_laws_by_stage(seg["source"])}
        if seg["law_name"] in existing_laws:
            law_id = existing_laws[seg["law_name"]]
        else:
            law = models.create_law(seg["law_name"], "", seg["source"], seg["target"])
            law_id = law["id"]
            summary["laws_created"] += 1

        existing_rules = {
            (r["fromPattern"], r["toReplacement"], r["orderInLaw"])
            for r in models.get_rules_by_law(law_id)
        }

        for i, (pattern, replacement) in enumerate(seg["rules"], start=1):
            if (pattern, replacement, i) in existing_rules:
                summary["rules_skipped"] += 1
                continue
            models.create_rule(pattern, replacement, i, law_id, seg["source"], seg["target"])
            summary["rules_created"] += 1

    summary["stages_created"] = len(existing_stages) - stages_before
    return summary