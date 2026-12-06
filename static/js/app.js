// Theme Management (Light / Dark)
function applyTheme(theme) {
    const html = document.documentElement;
    if (theme === 'light') {
        html.classList.remove('dark');
    } else {
        html.classList.add('dark');
    }
    localStorage.setItem('cs_prep_theme', theme);
    const label = document.getElementById('themeToggleLabel');
    if (label) label.textContent = theme === 'light' ? 'Dark Mode' : 'Light Mode';
    if (typeof window.onThemeChanged === 'function') {
        window.onThemeChanged(theme);
    }
}

function toggleTheme() {
    const isDark = document.documentElement.classList.contains('dark');
    applyTheme(isDark ? 'light' : 'dark');
}

document.addEventListener('DOMContentLoaded', () => {
    const saved = localStorage.getItem('cs_prep_theme') || 'dark';
    applyTheme(saved);
});

// Safe Markdown renderer using marked.js + DOMPurify XSS sanitization
function renderMarkdown(mdText) {
    if (!mdText) return '';
    if (typeof marked !== 'undefined') {
        const rawHtml = marked.parse(String(mdText));
        if (typeof DOMPurify !== 'undefined') {
            return DOMPurify.sanitize(rawHtml);
        }
        return rawHtml;
    }
    return String(mdText)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\n/g, '<br>');
}

// Render Citation Verification Badges (VERIFIED=green, IN_CORPUS=amber, UNVERIFIED=red)
function renderCitationBadges(report) {
    if (!report || !report.citations || !report.citations.length) {
        return '';
    }
    const s = report.summary || {};
    const warn = s.unverified > 0
        ? `<span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-rose-500/20 text-rose-400 border border-rose-500/40">AI-generated, ${s.unverified} unverified citation(s)</span>`
        : `<span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">All ${s.total} citations grounded</span>`;

    const chips = report.citations.map(c => {
        let cls = 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';
        let tip = 'Verified in retrieved ICSI context';
        if (c.status === 'IN_CORPUS') {
            cls = 'bg-amber-500/15 text-amber-400 border-amber-500/30';
            tip = 'Found elsewhere in your ICSI corpus';
        } else if (c.status === 'UNVERIFIED') {
            cls = 'bg-rose-500/15 text-rose-400 border-rose-500/40';
            tip = 'Not found in your ICSI material - verify before memorising';
        }
        const safeRaw = String(c.raw || '').replace(/"/g, '&quot;').replace(/</g, '&lt;');
        return `<span title="${tip}" class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-mono border cursor-help ${cls}">${safeRaw} <span class="opacity-70 text-[9px]">${c.status}</span></span>`;
    }).join(' ');

    return `<div class="mt-2 p-2.5 rounded-lg surface-muted space-y-1.5">
        <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
            <span class="font-semibold">Citation Check (hover for status)</span>
            ${warn}
        </div>
        <div class="flex flex-wrap gap-1.5">${chips}</div>
    </div>`;
}

// Clickable Grounded Source Chips (Phase 3)
function renderSourceChips(sources, limitedGrounding) {
    let html = '';
    if (limitedGrounding) {
        html += `<div class="mt-2 px-3 py-2 rounded-lg bg-amber-500/15 border border-amber-500/40 text-amber-400 text-xs font-medium">
            ⚠ Limited grounding for this paper - verify with official ICSI modules before relying on details.
        </div>`;
    }
    if (!sources || !sources.length) return html;
    const chips = sources.map((s, idx) => {
        if (s.chunk_id) {
            const label = s.doc_type === 'amendment'
                ? `Dec '26 Suppl. p.${s.page_num}`
                : `Module p.${s.page_num}`;
            return `<button type="button" onclick="openChunkModal(${s.chunk_id})"
                class="px-2.5 py-1 rounded-md text-[11px] font-mono surface-muted text-indigo-400 hover:border-indigo-500/50 transition"
                title="${String(s.snippet || '').replace(/"/g, '&quot;')}">${label}</button>`;
        }
        return `<span class="px-2.5 py-1 rounded-md text-[11px] font-mono surface-muted text-muted"
            title="${String(s.snippet || '').replace(/"/g, '&quot;')}">${s.session || ''} ${s.question_num || ''}</span>`;
    }).join(' ');
    return html + `<div class="mt-2 flex flex-wrap items-center gap-1.5 text-xs"><span class="text-[11px] text-muted font-medium">Sources:</span>${chips}</div>`;
}

async function openChunkModal(chunkId) {
    const modal = document.getElementById('chunkModal');
    if (!modal) return;
    modal.classList.remove('hidden');
    document.getElementById('chunkModalTitle').textContent = 'Loading source chunk...';
    document.getElementById('chunkModalMeta').textContent = '';
    document.getElementById('chunkModalBody').textContent = '';
    try {
        const res = await fetch(`/api/chunks/${chunkId}`);
        const c = await res.json();
        document.getElementById('chunkModalTitle').textContent = c.title || 'ICSI Source Excerpt';
        document.getElementById('chunkModalMeta').textContent = `${c.doc_type?.toUpperCase()} • ${c.source_file} • Page ${c.page_num} • Chunk #${c.id}`;
        document.getElementById('chunkModalBody').textContent = c.content || '';
    } catch (e) {
        document.getElementById('chunkModalBody').textContent = 'Failed to load chunk: ' + e.message;
    }
}

// Bookmark helper
async function bookmarkItem(subjectCode, title, sourceTag, questionText, answerText, btnEl) {
    try {
        const res = await fetch('/api/bookmarks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                subject_code: subjectCode,
                title,
                source_tag: sourceTag,
                question_text: questionText,
                answer_text: answerText
            })
        });
        if (res.ok && btnEl) {
            btnEl.textContent = 'Bookmarked ✓';
            btnEl.disabled = true;
            btnEl.classList.add('opacity-70');
        }
    } catch (e) {
        console.error(e);
    }
}

// Gemini API Key Modal
function openApiKeyModal() {
    document.getElementById('apiKeyModal').classList.remove('hidden');
}

function closeApiKeyModal() {
    document.getElementById('apiKeyModal').classList.add('hidden');
}

async function saveApiKeySettings(e) {
    e.preventDefault();
    const key = document.getElementById('modalApiKeyInput').value.trim();
    const model = document.getElementById('modalModelSelect').value;
    const statusEl = document.getElementById('modalKeyStatus');
    if (!key) {
        statusEl.textContent = 'Please enter a valid Gemini API key.';
        statusEl.className = 'text-xs text-rose-400 mt-2';
        return;
    }
    statusEl.textContent = 'Saving...';
    statusEl.className = 'text-xs text-slate-400 mt-2';
    try {
        const res = await fetch('/api/settings/api-key', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: key, model })
        });
        const data = await res.json();
        if (res.ok) {
            statusEl.textContent = 'Saved! Reloading...';
            statusEl.className = 'text-xs text-emerald-400 mt-2';
            setTimeout(() => window.location.reload(), 600);
        } else {
            statusEl.textContent = data.error || 'Failed to save key.';
            statusEl.className = 'text-xs text-rose-400 mt-2';
        }
    } catch (err) {
        statusEl.textContent = 'Network error: ' + err.message;
        statusEl.className = 'text-xs text-rose-400 mt-2';
    }
}
