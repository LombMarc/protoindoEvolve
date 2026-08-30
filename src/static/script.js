// -------- HELPERS --------
async function apiFetch(endpoint, options = {}) {
    const res = await fetch(`/api${endpoint}`, {
        headers: { 'Content-Type': 'application/json' },
        ...options
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
}

// -------- DROPDOWNS --------
// Fills every <select class="stage-select"> with the current list of stages.
async function populateStageSelects() {
    const stages = await apiFetch('/stages');
    document.querySelectorAll('select.stage-select').forEach(sel => {
        const prevValue = sel.value;
        sel.innerHTML = '<option value="" disabled selected>Select stage…</option>' +
            stages.map(s => `<option value="${s.name}">${s.name}</option>`).join('');
        if (stages.some(s => s.name === prevValue)) sel.value = prevValue;
    });
}

// Fills the Add Rule "Law" dropdown based on the chosen source stage.
async function onRuleSourceChange() {
    const stageName = document.getElementById('ruleSource').value;
    const lawSelect = document.getElementById('ruleLawId');
    if (!stageName) {
        lawSelect.innerHTML = '<option value="" disabled selected>Select source stage first…</option>';
        return;
    }
    const laws = await apiFetch(`/laws/${stageName}`);
    lawSelect.innerHTML = laws.length
        ? laws.map(l => `<option value="${l.id}">${l.name}</option>`).join('')
        : '<option value="" disabled selected>No laws for this stage — create one first</option>';
}

// -------- VIEW: Stages, Laws, Rules --------
async function loadStages() {
    const stages = await apiFetch('/stages');
    const list = document.getElementById('stageList');
    list.innerHTML = stages.map(s =>
        `<li class="list-group-item stage-item" data-id="${s.id}" data-name="${s.name}">${s.name} <span class="text-muted small">(id: ${s.id})</span></li>`
    ).join('');
    document.querySelectorAll('.stage-item').forEach(el => {
        el.onclick = () => loadLaws(el.dataset.id, el.dataset.name);
    });
}

async function loadLaws(stageId, stageName) {
    const laws = await apiFetch(`/laws/${stageName}`);
    const list = document.getElementById('lawList');
    list.innerHTML = laws.length ? laws.map(l =>
        `<li class="list-group-item law-item" data-id="${l.id}" data-name="${l.name}">${l.name} <span class="text-muted small">(id: ${l.id})</span></li>`
    ).join('') : `<li class="list-group-item text-muted">No laws for ${stageName}</li>`;

    document.querySelectorAll('.law-item').forEach(el => {
        el.onclick = () => loadRules(el.dataset.id);
    });
}

async function loadRules(lawId) {
    try {
        const rules = await apiFetch(`/rules?lawId=${lawId}`);
        const list = document.getElementById('ruleList');
        list.innerHTML = rules.length ? rules.map(r =>
            `<li class="list-group-item">${r.fromPattern} → ${r.toReplacement} (order: ${r.orderInLaw}) <span class="text-muted small">(id: ${r.id})</span></li>`
        ).join('') : `<li class="list-group-item text-muted">No rules for this law</li>`;
    } catch (e) {
        document.getElementById('ruleList').innerHTML = `<li class="list-group-item text-danger">Error loading rules</li>`;
    }
}

// -------- ADD: Stages, Laws, Rules --------
async function addStage() {
    const name = document.getElementById('stageName').value;
    const desc = document.getElementById('stageDesc').value;
    if (!name) return alert('Name required');
    await apiFetch('/stages', { method: 'POST', body: JSON.stringify({ name, description: desc }) });
    alert('Stage created!');
    loadStages();
    populateStageSelects();
}

async function addLaw() {
    const name = document.getElementById('lawName').value;
    const desc = document.getElementById('lawDesc').value;
    const source = document.getElementById('lawSource').value;
    const target = document.getElementById('lawTarget').value;
    if (!name || !source || !target) return alert('All fields required');
    await apiFetch('/laws', { method: 'POST', body: JSON.stringify({ name, description: desc, source_stage: source, target_stage: target }) });
    alert('Law created!');
}

async function addRule() {
    const from = document.getElementById('ruleFrom').value;
    const to = document.getElementById('ruleTo').value;
    const order = parseInt(document.getElementById('ruleOrder').value);
    const lawId = document.getElementById('ruleLawId').value;
    const source = document.getElementById('ruleSource').value;
    const target = document.getElementById('ruleTarget').value;
    if (!from || !to || isNaN(order) || !lawId || !source || !target) return alert('All fields required');
    await apiFetch('/rules', {
        method: 'POST', body: JSON.stringify({
            fromPattern: from, toReplacement: to, orderInLaw: order, lawId, sourceStage: source, targetStage: target
        })
    });
    alert('Rule created!');
}

// -------- IMPORT --------
async function importRulesFile() {
    const fileInput = document.getElementById('importFile');
    const initialStage = document.getElementById('importInitialStage').value || 'PIE';
    if (!fileInput.files.length) return alert('Choose a file first');

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    formData.append('initialStage', initialStage);

    const res = await fetch('/api/import', { method: 'POST', body: formData });
    const result = await res.json();
    if (!res.ok) {
        alert('Import failed: ' + (result.error || 'unknown error'));
        return;
    }
    alert(`Import complete — stages: ${result.stages_created}, laws: ${result.laws_created}, rules: ${result.rules_created} (skipped ${result.rules_skipped} duplicates)`);
    loadStages();
    populateStageSelects();
}

// -------- EVOLVE --------
async function evolveWord() {
    const word = document.getElementById('evolveWord').value;
    const stage = document.getElementById('evolveStage').value;
    if (!word || !stage) return alert('Word and Stage required');

    const result = await apiFetch('/evolve', { method: 'POST', body: JSON.stringify({ word, startStage: stage }) });
    const container = document.getElementById('evolutionResult');

    let html = `<div class="card"><div class="card-header">Original: <strong>${result.original}</strong></div>`;
    html += `<div class="card-body">`;
    if (result.steps.length === 0) {
        html += `<p class="text-muted">No changes applied.</p>`;
    } else {
        html += `<ul class="list-group">`;
        result.steps.forEach(step => {
            const label = step.rule.includes('no match') ? 'text-secondary' : 'text-success';
            html += `<li class="list-group-item ${label}">
                <span class="badge bg-info">${step.law || 'unknown law'}</span>
                ${step.rule}
                <span class="float-end"><strong>${step.intermediate}</strong></span>
            </li>`;
        });
        html += `</ul>`;
        html += `<hr><h5>Final: <span class="text-primary">${result.final}</span></h5>`;
    }
    html += `</div></div>`;
    container.innerHTML = html;
}

// -------- GRAPH (Cytoscape) --------
async function loadGraph() {
    const data = await apiFetch('/graph');
    cytoscape({
        container: document.getElementById('cy'),
        elements: [
            ...data.nodes.map(n => ({ data: { id: n.id, label: n.label, group: n.group } })),
            ...data.edges.map(e => ({ data: { source: e.source, target: e.target, label: e.label } }))
        ],
        style: [
            { selector: 'node', style: { 'label': 'data(label)', 'background-color': '#666', 'color': '#fff', 'text-valign': 'center' } },
            { selector: 'node[group="Stage"]', style: { 'background-color': '#4a90e2', 'shape': 'roundrectangle' } },
            { selector: 'node[group="Law"]', style: { 'background-color': '#e67e22', 'shape': 'diamond' } },
            { selector: 'node[group="Rule"]', style: { 'background-color': '#27ae60', 'shape': 'ellipse' } },
            { selector: 'edge', style: { 'width': 2, 'line-color': '#ccc', 'target-arrow-color': '#ccc', 'target-arrow-shape': 'triangle' } }
        ],
        layout: { name: 'breadthfirst', directed: true, padding: 30 }
    });
}

// -------- DOCS --------
async function loadDocs() {
    const container = document.getElementById('docsContent');
    try {
        const res = await fetch('/api/docs');
        if (!res.ok) throw new Error(await res.text());
        const markdown = await res.text();
        container.innerHTML = `<div class="card-body docs-body">${marked.parse(markdown)}</div>`;
    } catch (e) {
        container.innerHTML = `<div class="card-body text-danger">Could not load docs: ${e.message}</div>`;
    }
}

// -------- INIT --------
document.addEventListener('DOMContentLoaded', () => {
    loadStages();
    populateStageSelects();
    loadGraph();
    loadDocs();
});