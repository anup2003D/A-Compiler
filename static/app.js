/**
 * AI Compiler Frontend — JavaScript logic
 *
 * Handles:
 *  - API calls to the FastAPI backend
 *  - Pipeline stage progress simulation
 *  - JSON syntax highlighting
 *  - Tab management
 *  - Preview iframe management
 *  - Toast notifications
 */

// ===== STATE =====
let currentSessionId = null;
let currentResult = null;
let compiling = false;

// ===== EXAMPLE PROMPTS =====
const EXAMPLES = {
    crm: "Build a CRM with login, contacts management, deals pipeline, dashboard with analytics, role-based access for admin and sales reps. Admins can see all contacts and analytics. Sales reps can only see their own contacts and deals. Include a premium plan with advanced reporting and export features.",
    ecommerce: "Build an e-commerce platform with product catalog, shopping cart, checkout with payment processing, order tracking, and admin dashboard. Customers can browse products, add to cart, and place orders. Admins can manage products, view orders, and see revenue analytics.",
    lms: "Build a learning management system where instructors can create courses with modules and lessons. Students can enroll, track progress, and submit assignments. Include quizzes, certificates, and a student dashboard showing enrolled courses and completion rates.",
    helpdesk: "Build a customer support helpdesk system. Customers can submit tickets with a subject and description, track ticket status, and reply to support messages. Support agents can view assigned tickets, reply, and change status. Managers can assign tickets and view agent performance analytics.",
    blog: "Build a blog platform where authors can write and publish articles with rich text, images, and tags. Readers can browse, search, and comment on articles. Include categories, featured articles, and an admin panel for managing content and users.",
    todo: "A todo app with task lists, priorities, and due dates."
};

// ===== API CALLS =====
async function compilePrompt() {
    const promptInput = document.getElementById('prompt-input');
    const prompt = promptInput.value.trim();

    if (!prompt) {
        showToast('Please enter a prompt', 'error');
        return;
    }

    if (prompt.length < 3) {
        showToast('Prompt must be at least 3 characters', 'error');
        return;
    }

    if (compiling) return;
    compiling = true;

    // UI updates
    const compileBtn = document.getElementById('compile-btn');
    compileBtn.disabled = true;
    compileBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Compiling...';
    document.getElementById('preview-btn').style.display = 'none';
    document.getElementById('copy-btn').style.display = 'none';

    // Show pipeline
    const pipelineViz = document.getElementById('pipeline-viz');
    pipelineViz.style.display = 'block';
    resetPipeline();

    // Show loading
    showLoading('Stage 1: Extracting intent...');

    // Simulate pipeline progress
    simulatePipelineProgress();

    try {
        const response = await fetch('/api/compile', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt }),
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Compilation failed');
        }

        const result = await response.json();
        currentResult = result;
        currentSessionId = result.session_id;

        // Complete all stages
        completeAllStages(result.stage_reached || 5);

        // Update output
        displayResult(result);

        if (result.success) {
            showToast('Compilation successful!', 'success');
            if (result.preview_available) {
                document.getElementById('preview-btn').style.display = 'inline-flex';
            }
            document.getElementById('copy-btn').style.display = 'inline-flex';
        } else {
            showToast('Compilation failed: ' + (result.error || 'Unknown error'), 'error');
        }

    } catch (error) {
        showToast('Error: ' + error.message, 'error');
        setStageError(getCurrentActiveStage());
    } finally {
        hideLoading();
        compileBtn.disabled = false;
        compileBtn.innerHTML = '<i class="fas fa-play"></i> Compile';
        compiling = false;
    }
}

// ===== PIPELINE PROGRESS =====
let progressInterval = null;

function simulatePipelineProgress() {
    const stages = [
        { stage: 1, text: 'Stage 1: Extracting intent...', delay: 2000 },
        { stage: 2, text: 'Stage 2: Designing architecture...', delay: 5000 },
        { stage: 3, text: 'Stage 3: Generating schemas...', delay: 9000 },
        { stage: 4, text: 'Stage 4: Checking consistency...', delay: 18000 },
        { stage: 5, text: 'Stage 5: Optimizing output...', delay: 20000 },
    ];

    stages.forEach(({ stage, text, delay }) => {
        setTimeout(() => {
            if (compiling) {
                setStageActive(stage);
                updateLoadingText(text);
                if (stage > 1) {
                    setStageComplete(stage - 1);
                }
            }
        }, delay);
    });
}

function resetPipeline() {
    for (let i = 1; i <= 5; i++) {
        const el = document.getElementById(`stage-${i}`);
        el.className = 'pipeline-stage';
    }
}

function setStageActive(n) {
    const el = document.getElementById(`stage-${n}`);
    if (el) el.className = 'pipeline-stage active';
}

function setStageComplete(n) {
    const el = document.getElementById(`stage-${n}`);
    if (el) el.className = 'pipeline-stage complete';
}

function setStageError(n) {
    const el = document.getElementById(`stage-${n}`);
    if (el) el.className = 'pipeline-stage error';
}

function completeAllStages(upTo) {
    for (let i = 1; i <= upTo; i++) {
        setStageComplete(i);
    }
    for (let i = upTo + 1; i <= 5; i++) {
        const el = document.getElementById(`stage-${i}`);
        if (el && el.classList.contains('active')) {
            setStageError(i);
        }
    }
}

function getCurrentActiveStage() {
    for (let i = 5; i >= 1; i--) {
        const el = document.getElementById(`stage-${i}`);
        if (el && el.classList.contains('active')) return i;
    }
    return 1;
}

// ===== DISPLAY RESULTS =====
function displayResult(result) {
    // Show metrics
    if (result.metrics) {
        const m = result.metrics;
        document.getElementById('metrics-grid').style.display = 'grid';
        document.getElementById('metric-latency').textContent = formatLatency(m.total_latency_ms);
        document.getElementById('metric-tokens').textContent = formatNumber(m.total_tokens_used);
        document.getElementById('metric-cost').textContent = '$' + (m.estimated_cost_usd || 0).toFixed(4);
        document.getElementById('metric-retries').textContent = m.total_retries || 0;
    }

    // Fill JSON tabs
    if (result.intent) {
        document.getElementById('json-intent').innerHTML = syntaxHighlight(result.intent);
    }
    if (result.architecture) {
        document.getElementById('json-architecture').innerHTML = syntaxHighlight(result.architecture);
    }
    if (result.compiled_app) {
        const app = result.compiled_app;
        document.getElementById('json-db').innerHTML = syntaxHighlight(app.db_schema);
        document.getElementById('json-api').innerHTML = syntaxHighlight(app.api_schema);
        document.getElementById('json-ui').innerHTML = syntaxHighlight(app.ui_schema);
        document.getElementById('json-auth').innerHTML = syntaxHighlight(app.auth_schema);
        document.getElementById('json-full').innerHTML = syntaxHighlight(app);
    }

    // Build overview
    buildOverview(result);

    // Load preview if available
    if (result.preview_available && currentSessionId) {
        const iframe = document.getElementById('preview-frame');
        iframe.src = `/api/preview/${currentSessionId}`;
    }

    // Switch to overview tab
    switchTab('overview');
}

function buildOverview(result) {
    const overviewEl = document.getElementById('overview-content');
    const emptyEl = document.getElementById('empty-state');

    if (!result.success) {
        emptyEl.style.display = 'none';
        overviewEl.style.display = 'block';
        overviewEl.innerHTML = `
            <div style="padding:1rem;background:rgba(248,113,113,0.1);border:1px solid var(--danger);border-radius:var(--radius-sm);">
                <h3 style="color:var(--danger);margin-bottom:0.5rem;"><i class="fas fa-exclamation-triangle"></i> Compilation Failed</h3>
                <p style="color:var(--text-secondary);font-size:0.9rem;">${result.error || 'Unknown error'}</p>
                <p style="color:var(--text-muted);font-size:0.8rem;margin-top:0.5rem;">Reached Stage ${result.stage_reached}/5</p>
            </div>`;
        return;
    }

    emptyEl.style.display = 'none';
    overviewEl.style.display = 'block';

    const app = result.compiled_app;
    let html = `
        <h3 style="margin-bottom:1rem;font-size:1.1rem;">
            <i class="fas fa-check-circle" style="color:var(--success);"></i>
            ${app.app_name}
        </h3>
        <p style="color:var(--text-secondary);margin-bottom:1.5rem;font-size:0.9rem;">${app.app_description}</p>
    `;

    // Stats summary
    html += `<div class="metrics-grid" style="margin-bottom:1.5rem;">
        <div class="metric-card">
            <div class="metric-label">DB Tables</div>
            <div class="metric-value">${app.db_schema?.tables?.length || 0}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">API Endpoints</div>
            <div class="metric-value">${app.api_schema?.endpoints?.length || 0}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">UI Pages</div>
            <div class="metric-value">${app.ui_schema?.pages?.length || 0}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Auth Roles</div>
            <div class="metric-value">${app.auth_schema?.roles?.length || 0}</div>
        </div>
    </div>`;

    // Consistency report
    if (result.consistency_report) {
        const cr = result.consistency_report;
        const statusColor = cr.is_consistent ? 'var(--success)' : 'var(--warning)';
        const statusText = cr.is_consistent ? 'Consistent' : 'Issues Found';
        html += `
        <div class="info-section">
            <h4><i class="fas fa-link" style="color:${statusColor}"></i> Cross-Layer Consistency: ${statusText}</h4>
            <p style="font-size:0.8rem;color:var(--text-muted);margin-bottom:0.5rem;">
                ${cr.checks_performed} checks performed · ${cr.errors_found} errors · ${cr.warnings_found} warnings
            </p>`;
        if (cr.issues && cr.issues.length > 0) {
            html += '<ul class="info-list">';
            cr.issues.slice(0, 5).forEach(issue => {
                const cls = issue.severity === 'warning' ? 'warning' : '';
                html += `<li class="${cls}"><strong>[${issue.layer}]</strong> ${issue.description}</li>`;
            });
            if (cr.issues.length > 5) {
                html += `<li>... and ${cr.issues.length - 5} more issues</li>`;
            }
            html += '</ul>';
        }
        html += '</div>';
    }

    // Assumptions
    if (app.assumptions && app.assumptions.length > 0) {
        html += `
        <div class="info-section">
            <h4><i class="fas fa-lightbulb" style="color:var(--warning);"></i> Assumptions Made</h4>
            <ul class="info-list">
                ${app.assumptions.map(a => `<li>${a}</li>`).join('')}
            </ul>
        </div>`;
    }

    // Warnings
    if (app.warnings && app.warnings.length > 0) {
        html += `
        <div class="info-section">
            <h4><i class="fas fa-exclamation-triangle" style="color:var(--warning);"></i> Warnings</h4>
            <ul class="info-list">
                ${app.warnings.map(w => `<li class="warning">${w}</li>`).join('')}
            </ul>
        </div>`;
    }

    overviewEl.innerHTML = html;
}

// ===== TABS =====
function switchTab(tabName) {
    // Update tab buttons
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelector(`.tab[data-tab="${tabName}"]`)?.classList.add('active');

    // Update tab content
    document.querySelectorAll('.tab-content').forEach(c => {
        c.style.display = 'none';
        c.classList.remove('active');
    });
    const content = document.getElementById(`tab-${tabName}`);
    if (content) {
        content.style.display = 'block';
        content.classList.add('active');
    }
}

// ===== JSON SYNTAX HIGHLIGHTING =====
function syntaxHighlight(obj) {
    let json = JSON.stringify(obj, null, 2);
    if (!json) return '';

    // Escape HTML
    json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

    // Apply syntax colors
    return json.replace(
        /("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g,
        function (match) {
            let cls = 'json-number';
            if (/^"/.test(match)) {
                if (/:$/.test(match)) {
                    cls = 'json-key';
                } else {
                    cls = 'json-string';
                }
            } else if (/true|false/.test(match)) {
                cls = 'json-boolean';
            } else if (/null/.test(match)) {
                cls = 'json-null';
            }
            return `<span class="${cls}">${match}</span>`;
        }
    );
}

// ===== UTILITIES =====
function formatLatency(ms) {
    if (!ms) return '—';
    if (ms < 1000) return Math.round(ms) + 'ms';
    return (ms / 1000).toFixed(1) + 's';
}

function formatNumber(n) {
    if (!n) return '0';
    if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
    if (n >= 1000) return (n / 1000).toFixed(1) + 'K';
    return n.toString();
}

function updateCharCount() {
    const input = document.getElementById('prompt-input');
    document.getElementById('char-count').textContent = input.value.length + ' chars';
}

function useExample(key) {
    const prompt = EXAMPLES[key];
    if (prompt) {
        document.getElementById('prompt-input').value = prompt;
        updateCharCount();
    }
}

function clearAll() {
    document.getElementById('prompt-input').value = '';
    updateCharCount();
    currentResult = null;
    currentSessionId = null;
    document.getElementById('preview-btn').style.display = 'none';
    document.getElementById('copy-btn').style.display = 'none';
    document.getElementById('metrics-grid').style.display = 'none';
    document.getElementById('pipeline-viz').style.display = 'none';
    document.getElementById('empty-state').style.display = 'block';
    document.getElementById('overview-content').style.display = 'none';

    // Reset JSON viewers
    ['intent', 'architecture', 'db', 'api', 'ui', 'auth', 'full'].forEach(id => {
        const el = document.getElementById(`json-${id}`);
        if (el) el.innerHTML = 'Waiting for compilation...';
    });

    switchTab('overview');
}

function copyOutput() {
    if (!currentResult?.compiled_app) return;
    const text = JSON.stringify(currentResult.compiled_app, null, 2);
    navigator.clipboard.writeText(text).then(() => {
        showToast('JSON copied to clipboard!', 'success');
    }).catch(() => {
        showToast('Failed to copy', 'error');
    });
}

function openPreview() {
    if (!currentSessionId) return;
    window.open(`/api/preview/${currentSessionId}`, '_blank');
}

// ===== LOADING =====
function showLoading(text) {
    const overlay = document.getElementById('loading-overlay');
    overlay.style.display = 'flex';
    updateLoadingText(text);
}

function hideLoading() {
    document.getElementById('loading-overlay').style.display = 'none';
}

function updateLoadingText(text) {
    document.getElementById('loading-text').textContent = text;
}

// ===== TOAST =====
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    const icon = type === 'success' ? 'fas fa-check-circle' : 'fas fa-exclamation-circle';
    toast.innerHTML = `<i class="${icon}" style="color:var(--${type === 'success' ? 'success' : 'danger'})"></i> ${message}`;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

// ===== HEALTH CHECK =====
async function checkHealth() {
    try {
        const res = await fetch('/api/health');
        const data = await res.json();
        const dot = document.getElementById('status-dot');
        const text = document.getElementById('status-text');
        if (data.groq_api_key_configured) {
            dot.style.background = 'var(--success)';
            text.textContent = 'Ready';
        } else {
            dot.style.background = 'var(--danger)';
            text.textContent = 'API Key Missing';
        }
    } catch {
        document.getElementById('status-dot').style.background = 'var(--danger)';
        document.getElementById('status-text').textContent = 'Offline';
    }
}

// Init
document.addEventListener('DOMContentLoaded', checkHealth);
