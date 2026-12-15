let modules = null;

async function loadModules() {
    const res = await fetch('/api/modules');
    modules = await res.json();
    renderTargets();
    renderCapabilities();
    renderObfuscation();
    renderPackers();
    renderDropdowns();
}

function getTargetOS() {
    const el = document.getElementById('target_os');
    return el ? el.value : 'windows';
}

function renderTargets() {
    const osEl = document.getElementById('target_os');
    osEl.innerHTML = modules.targets.os.map(o =>
        `<option value="${o.name}">${o.name} — ${o.description}</option>`
    ).join('');

    const archEl = document.getElementById('target_arch');
    archEl.innerHTML = modules.targets.arch.map(a =>
        `<option value="${a.name}">${a.name} — ${a.description}</option>`
    ).join('');

    osEl.addEventListener('change', () => renderCapabilities());
}

function renderOption(capName, key, opt) {
    if (opt.type === 'select') {
        const options = opt.choices.map(c =>
            `<option value="${c}" ${c === opt.default ? 'selected' : ''}>${c}</option>`
        ).join('');
        return `<div class="field"><label>${key}</label><select data-cap="${capName}" data-opt="${key}" data-opttype="select">${options}</select></div>`;
    } else if (opt.type === 'number') {
        return `<div class="field"><label>${key}</label><input type="number" data-cap="${capName}" data-opt="${key}" data-opttype="number" value="${opt.default}" /></div>`;
    } else if (opt.type === 'text') {
        return `<div class="field"><label>${key}</label><input type="text" data-cap="${capName}" data-opt="${key}" data-opttype="text" value="${opt.default || ''}" /></div>`;
    } else if (opt.type === 'checkbox') {
        return `<div class="field"><label><input type="checkbox" data-cap="${capName}" data-opt="${key}" data-opttype="checkbox" ${opt.default ? 'checked' : ''} /> ${key.replace(/_/g, ' ')}</label></div>`;
    } else if (opt.type === 'multiselect') {
        const items = opt.choices.map(c => {
            const checked = (opt.default || []).includes(c) ? 'checked' : '';
            return `<label class="ms-item"><input type="checkbox" data-cap="${capName}" data-opt="${key}" data-opttype="multiselect" value="${c}" ${checked} /> ${c}</label>`;
        }).join('');
        return `<div class="field"><label>${key}</label><div class="multiselect">${items}</div></div>`;
    }
    return '';
}

function renderCapabilities() {
    const el = document.getElementById('capabilities');
    const targetOS = getTargetOS();

    const filtered = modules.capabilities.filter(cap =>
        cap.platforms.includes(targetOS)
    );

    el.innerHTML = filtered.map(cap => {
        const opts = Object.entries(cap.options || {}).map(([key, opt]) =>
            renderOption(cap.name, key, opt)
        ).join('');

        const platformBadges = cap.platforms.map(p =>
            `<span class="badge badge-${p}">${p}</span>`
        ).join('');

        return `
            <div class="module-item">
                <input type="checkbox" id="cap_${cap.name}" data-cap="${cap.name}" />
                <span class="mod-name">${cap.name.replace(/_/g, ' ')}</span>
                <span class="mod-desc">${cap.description}</span>
                <span class="mod-badges">${platformBadges}</span>
            </div>
            ${opts ? `<div class="module-options" id="opts_${cap.name}">${opts}</div>` : ''}
        `;
    }).join('');
}

function renderObfuscation() {
    const el = document.getElementById('obfuscation');
    el.innerHTML = modules.obfuscation.map(ob => `
        <div class="module-item">
            <input type="checkbox" id="obf_${ob.name}" data-obf="${ob.name}" />
            <span class="mod-name">${ob.name.replace(/_/g, ' ')}</span>
            <span class="mod-desc">${ob.description}</span>
        </div>
    `).join('');
}

function renderPackers() {
    const el = document.getElementById('packers');
    el.innerHTML = modules.packers.map(p => `
        <div class="packer-item">
            <input type="radio" name="packer" value="${p.name}" ${p.name === 'none' ? 'checked' : ''} />
            <span class="mod-name">${p.name}</span>
            <span class="mod-desc">${p.description}</span>
        </div>
    `).join('');
}

function renderDropdowns() {
    const ep = document.getElementById('entry_point');
    ep.innerHTML = modules.entry_points.map(e => `<option value="${e}">${e}</option>`).join('');

    const of = document.getElementById('output_format');
    of.innerHTML = modules.output_formats.map(f => `<option value="${f}">${f}</option>`).join('');
}

function buildConfig() {
    const capabilities = [];
    document.querySelectorAll('input[type="checkbox"][data-cap]:not([data-opt])').forEach(cb => {
        if (!cb.checked) return;
        const cap = { name: cb.dataset.cap, runs_in_loop: true };

        document.querySelectorAll(`[data-cap="${cb.dataset.cap}"][data-opt]`).forEach(opt => {
            const optType = opt.dataset.opttype;
            const key = opt.dataset.opt;

            if (optType === 'multiselect') {
                if (!cap[key]) cap[key] = [];
                if (opt.checked) cap[key].push(opt.value);
            } else if (optType === 'checkbox') {
                cap[key] = opt.checked;
            } else if (optType === 'number') {
                cap[key] = parseInt(opt.value);
            } else {
                cap[key] = opt.value;
            }
        });

        capabilities.push(cap);
    });

    const obfuscation = {};
    document.querySelectorAll('[data-obf]').forEach(cb => {
        obfuscation[cb.dataset.obf] = cb.checked;
    });

    return {
        name: document.getElementById('name').value,
        c2_host: document.getElementById('c2_host').value,
        c2_port: parseInt(document.getElementById('c2_port').value),
        sleep_interval: parseInt(document.getElementById('sleep_interval').value),
        jitter_percent: parseInt(document.getElementById('jitter_percent').value),
        target: {
            os: document.getElementById('target_os').value,
            arch: document.getElementById('target_arch').value,
        },
        capabilities,
        obfuscation,
        execution: {
            entry_point: document.getElementById('entry_point').value,
            output_format: document.getElementById('output_format').value,
            persistence: document.getElementById('persistence').checked,
            static_link: document.getElementById('static_link').checked,
        },
        packer: document.querySelector('input[name="packer"]:checked').value,
    };
}

async function doBuild(e) {
    e.preventDefault();
    const btn = document.getElementById('buildBtn');
    const resultCard = document.getElementById('resultCard');
    const resultContent = document.getElementById('resultContent');
    const sourceCard = document.getElementById('sourceCard');

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Building...';
    resultCard.style.display = 'block';
    sourceCard.style.display = 'none';
    resultContent.innerHTML = '<span class="spinner"></span> Generating and compiling...';

    try {
        const config = buildConfig();
        const res = await fetch('/api/build', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(config),
        });
        const result = await res.json();

        if (result.status === 'success') {
            const filename = result.binary.split('/').pop();
            resultContent.innerHTML = `
                <p class="result-success">Build successful — ${config.target.os}/${config.target.arch}</p>
                <div class="result-meta">
                    <span>Build: ${result.build_id}</span>
                    <span>Size: ${(result.binary_size / 1024).toFixed(1)} KB</span>
                </div>
                <button class="btn-download" onclick="window.location='/api/download/${result.build_id}/${filename}'">
                    Download ${filename}
                </button>
                <button class="btn-source" onclick="viewSource('${result.build_id}')">
                    View Source
                </button>
            `;
        } else {
            resultContent.innerHTML = `
                <p class="result-error">Build failed at stage: ${result.status}</p>
                <pre>${(result.errors || []).join('\\n')}</pre>
                ${result.build_id ? `<button class="btn-source" onclick="viewSource('${result.build_id}')">View Generated Source</button>` : ''}
            `;
        }
    } catch (err) {
        resultContent.innerHTML = `<p class="result-error">Error: ${err.message}</p>`;
    }

    btn.disabled = false;
    btn.textContent = 'Build Implant';
}

async function viewSource(buildId) {
    const sourceCard = document.getElementById('sourceCard');
    const sourceContent = document.getElementById('sourceContent');
    sourceCard.style.display = 'block';

    const res = await fetch(`/api/builds/${buildId}/source`);
    const data = await res.json();

    sourceContent.innerHTML = Object.entries(data.sources)
        .map(([name, code]) => `
            <div class="source-file">
                <h3>${name}</h3>
                <pre>${code.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>
            </div>
        `).join('');
}

document.getElementById('buildForm').addEventListener('submit', doBuild);
loadModules();
