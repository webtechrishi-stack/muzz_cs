let activeSessionId = null;
let activeMode = 'Explain';
let sessionsCache = [];
let activeAbortController = null;
let attachedContext = null;

document.addEventListener('DOMContentLoaded', () => {
    const boot = window.CHAT_BOOT || {};
    if (boot.attachType && boot.attachId) {
        attachedContext = { type: boot.attachType, id: boot.attachId };
        const badge = document.getElementById('attachedBadge');
        if (badge) {
            badge.textContent = `Attached: ${boot.attachType.toUpperCase()} #${boot.attachId}`;
            badge.classList.remove('hidden');
        }
    }
    if (boot.prefillPrompt) {
        document.getElementById('chatInput').value = boot.prefillPrompt;
    }

    const inputEl = document.getElementById('chatInput');
    inputEl?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    loadSessions();
    loadGreetingCard();
});

async function loadGreetingCard() {
    const slot = document.getElementById('greetingCardSlot');
    if (!slot) return;
    try {
        const res = await fetch('/api/chat/greeting');
        if (!res.ok) return;
        const g = await res.json();
        slot.innerHTML = `
            <div class="p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-xs flex flex-wrap items-center justify-between gap-2">
                <div>
                    <div class="font-semibold text-heading">Hi ${g.student_name || 'Muskan'}! 😊 <span class="text-indigo-400 font-mono">${g.days_left} days left</span> to Dec 2026</div>
                    <div class="text-muted mt-0.5">Today's priority: <strong class="text-body">${g.suggested_topic}</strong></div>
                </div>
                ${g.due_flashcard ? `<button type="button" onclick="useStarterPrompt('Quiz me on: ${String(g.due_flashcard.front).replace(/'/g, '')}')" class="px-2.5 py-1 rounded-lg surface-muted text-indigo-400 font-medium">Revise 1 Due Flashcard</button>` : ''}
            </div>
        `;
    } catch (_) {}
}

function selectMode(mode) {
    activeMode = mode;
    document.querySelectorAll('.mode-chip').forEach(btn => {
        const isSel = btn.dataset.mode === mode;
        btn.className = `mode-chip px-2.5 py-1 rounded-full text-[11px] font-medium border transition ${
            isSel ? 'bg-indigo-600 text-white border-indigo-500' : 'surface-muted text-muted hover:text-heading'
        }`;
    });
    const revBox = document.getElementById('reviewAnswerBox');
    if (revBox) {
        revBox.classList.toggle('hidden', mode !== 'Review My Answer');
    }
}

function toggleSourcesDrawer() {
    document.getElementById('sourcesDrawer')?.classList.toggle('hidden');
}

function useStarterPrompt(txt) {
    const input = document.getElementById('chatInput');
    input.value = txt;
    sendMessage();
}

function startNewChat() {
    activeSessionId = null;
    const feed = document.getElementById('chatMessages');
    const empty = document.getElementById('emptyChatState');
    feed.innerHTML = '';
    if (empty) {
        empty.classList.remove('hidden');
        feed.appendChild(empty);
    }
    renderSessionsList();
}

async function loadSessions() {
    try {
        const res = await fetch('/api/chat/sessions');
        const data = await res.json();
        sessionsCache = data.sessions || [];
        renderSessionsList();
    } catch (e) {
        console.error(e);
    }
}

function renderSessionsList() {
    const q = (document.getElementById('sessionSearch')?.value || '').toLowerCase();
    const list = document.getElementById('sessionsList');
    if (!list) return;
    const filtered = sessionsCache.filter(s => (s.title || '').toLowerCase().includes(q));
    if (!filtered.length) {
        list.innerHTML = '<div class="text-muted text-center py-4">No chats yet.</div>';
        return;
    }
    list.innerHTML = filtered.map(s => {
        const active = s.id === activeSessionId;
        return `<div class="group flex items-center justify-between gap-1 p-2 rounded-lg cursor-pointer ${active ? 'bg-indigo-600/20 border border-indigo-500/40 text-heading' : 'surface-muted text-body hover:border-indigo-500/30'}"
                     onclick="openSession(${s.id})">
            <div class="truncate flex-1">
                <div class="truncate font-medium">${escapeHtml(s.title)}</div>
                <div class="text-[10px] text-muted">${s.subject_code || 'All'} • ${s.mode}</div>
            </div>
            <div class="hidden group-hover:flex items-center gap-1 shrink-0" onclick="event.stopPropagation()">
                <button type="button" onclick="renameSession(${s.id}, '${escapeAttr(s.title)}')" class="px-1 text-muted hover:text-heading" title="Rename">✎</button>
                <button type="button" onclick="deleteSession(${s.id})" class="px-1 text-rose-400 hover:text-rose-300" title="Delete">✕</button>
            </div>
        </div>`;
    }).join('');
}

async function openSession(id) {
    activeSessionId = id;
    renderSessionsList();
    const res = await fetch(`/api/chat/sessions/${id}`);
    const data = await res.json();
    const sess = data.session || {};
    if (sess.subject_code) document.getElementById('chatSubject').value = sess.subject_code;
    if (sess.mode) selectMode(sess.mode);

    const feed = document.getElementById('chatMessages');
    feed.innerHTML = '';
    (data.messages || []).forEach(m => {
        appendMessageBubble(m.role, m.content, m.sources || [], m.citations || {}, m.id);
    });
    feed.scrollTop = feed.scrollHeight;
}

async function renameSession(id, oldTitle) {
    const next = prompt('Rename chat:', oldTitle);
    if (!next || !next.trim()) return;
    await fetch(`/api/chat/sessions/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: next.trim() })
    });
    loadSessions();
}

async function deleteSession(id) {
    await fetch(`/api/chat/sessions/${id}`, { method: 'DELETE' });
    if (activeSessionId === id) startNewChat();
    loadSessions();
}

function parseSlashCommand(raw) {
    const s = raw.trim();
    if (!s.startsWith('/')) return { text: s };
    const [cmd, ...rest] = s.split(/\s+/);
    const arg = rest.join(' ').trim();
    const map = {
        '/explain': { mode: 'Explain', text: `Explain ${arg} with exact statutory provisions and 1-mark-per-point exam answer format.` },
        '/case': { mode: 'Case Study', text: `Create and solve a realistic ICSI exam case study on: ${arg}` },
        '/draft': { mode: 'Drafting', text: `Draft a standard ICSI specimen for: ${arg}` },
        '/section': { mode: 'Explain', text: `Explain Section ${arg} with applicability, procedure, time limits, and penalties.` },
        '/form': { mode: 'Quick Revision', text: `Explain Form ${arg}: statutory section, filing timeline, attachments, and penalties.` },
        '/amend': { mode: 'Amendments', text: `Summarize key December 2026 amendments (up to 31 May 2026) for ${arg || 'this subject'}.` },
        '/plan': { mode: 'Exam Strategy', text: `Create a focused ${arg || '3'}-day CS Professional revision plan.` },
        '/quiz': { mode: 'Quick Revision', text: `Give me 5 rapid-fire exam questions on ${arg} with hidden/collapsible answers.` },
        '/compare': { mode: 'Explain', text: `Compare ${arg} in a clear table with CA-vs-CS and exam presentation points.` },
    };
    return map[cmd.toLowerCase()] || { text: s };
}

function formatMentorMarkdown(rawMd) {
    let html = renderMarkdown(rawMd);
    // Convert special blockquotes into styled callout cards
    const callouts = [
        { key: 'Quick Answer:', cls: 'border-indigo-500/50 bg-indigo-500/10' },
        { key: 'Exam Tip:', cls: 'border-emerald-500/50 bg-emerald-500/10' },
        { key: 'Common Mistake:', cls: 'border-rose-500/50 bg-rose-500/10' },
        { key: 'CA vs CS:', cls: 'border-sky-500/50 bg-sky-500/10' },
        { key: 'Amendment Alert:', cls: 'border-amber-500/50 bg-amber-500/10' },
        { key: 'Verification Note:', cls: 'border-rose-500/50 bg-rose-500/10' },
    ];
    callouts.forEach(c => {
        html = html.replace(
            new RegExp(`<blockquote>\\s*<p>\\s*(?:⚠️\\s*)?<strong>${c.key}</strong>`, 'gi'),
            `<blockquote class="p-3 rounded-xl border-l-4 ${c.cls} my-2 not-italic"><p><strong>${c.key}</strong>`
        );
    });
    return html;
}

function extractFollowUps(text) {
    const idx = text.search(/Suggested Follow-ups?:/i);
    if (idx === -1) return [];
    const tail = text.slice(idx);
    return tail.split('\n')
        .map(l => l.replace(/^[-*\d.)\s]+/, '').trim())
        .filter(l => l.length > 10 && !/Suggested Follow-ups/i.test(l))
        .slice(0, 3);
}

function appendMessageBubble(role, content, sources = [], citReport = {}, msgId = null, customHtml = '') {
    const feed = document.getElementById('chatMessages');
    document.getElementById('emptyChatState')?.classList.add('hidden');

    const wrap = document.createElement('div');
    wrap.className = role === 'user' ? 'flex justify-end' : 'flex justify-start';

    if (role === 'user') {
        wrap.innerHTML = `<div class="max-w-[82%] px-4 py-2.5 rounded-2xl bg-indigo-600 text-white text-sm whitespace-pre-wrap">${escapeHtml(content)}</div>`;
    } else {
        const bodyHtml = customHtml || formatMentorMarkdown(content);
        const followUps = extractFollowUps(content);
        const followHtml = followUps.length
            ? `<div class="flex flex-wrap gap-1.5 mt-2">${followUps.map(f =>
                `<button type="button" onclick="useStarterPrompt('${escapeAttr(f)}')" class="px-2.5 py-1 rounded-full text-[11px] surface-muted text-indigo-400 hover:border-indigo-500/40">${escapeHtml(f)}</button>`
              ).join('')}</div>`
            : '';

        const actionsHtml = msgId ? `
            <div class="flex flex-wrap items-center gap-2 pt-2 text-[11px] text-muted">
                <button type="button" onclick="copyText(this)" data-txt="${escapeAttr(content)}" class="px-2 py-0.5 rounded surface-muted hover:text-heading">Copy</button>
                <button type="button" onclick="regenerateLast()" class="px-2 py-0.5 rounded surface-muted hover:text-heading">Regenerate</button>
                <button type="button" onclick="bookmarkChatMsg(${msgId}, this)" class="px-2 py-0.5 rounded surface-muted hover:text-heading">Bookmark</button>
                <button type="button" onclick="flashcardsFromMsg(${msgId}, this)" class="px-2 py-0.5 rounded surface-muted hover:text-heading">Make Flashcards</button>
                <a href="/practice?subject=${encodeURIComponent(document.getElementById('chatSubject').value || '531')}" class="px-2 py-0.5 rounded surface-muted text-indigo-400 hover:underline">Practice Topic</a>
                <button type="button" onclick="sendFeedback(${msgId}, 'up', this)" class="px-2 py-0.5 rounded surface-muted hover:text-emerald-400">👍</button>
                <button type="button" onclick="sendFeedback(${msgId}, 'down', this)" class="px-2 py-0.5 rounded surface-muted hover:text-rose-400">👎</button>
            </div>` : '';

        wrap.innerHTML = `
            <div class="max-w-[92%] w-full space-y-2 surface-muted p-4 rounded-2xl">
                <div class="markdown-body text-body text-sm msg-body">${bodyHtml}</div>
                <div class="msg-sources">${renderSourceChips(sources, false)}</div>
                <div class="msg-citations">${renderCitationBadges(citReport)}</div>
                ${actionsHtml}
                ${followHtml}
            </div>
        `;
        updateDrawer(sources, citReport);
    }

    feed.appendChild(wrap);
    feed.scrollTop = feed.scrollHeight;
    return wrap;
}

function updateDrawer(sources, citReport) {
    const dc = document.getElementById('drawerCitations');
    const ds = document.getElementById('drawerSources');
    if (dc) dc.innerHTML = renderCitationBadges(citReport) || '<span class="text-muted">No statutory citations detected.</span>';
    if (ds) ds.innerHTML = renderSourceChips(sources, false) || '';
}

async function sendMessage(isRegen = false) {
    const input = document.getElementById('chatInput');
    const raw = isRegen ? (window._lastUserMsg || '') : input.value.trim();
    if (!raw) return;

    const parsed = parseSlashCommand(raw);
    if (parsed.mode) selectMode(parsed.mode);
    const msgText = parsed.text;
    window._lastUserMsg = msgText;

    if (!isRegen) {
        input.value = '';
        appendMessageBubble('user', raw);
    }

    // Special "Review My Answer" rubric integration
    if (activeMode === 'Review My Answer' && !isRegen) {
        const qTitle = document.getElementById('reviewQuestionInput')?.value.trim() || 'Practice Answer';
        const evalRes = await fetch('/api/practice/evaluate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                subject_code: document.getElementById('chatSubject').value || '531',
                question_type: 'Case Study',
                marks: 10,
                question_text: qTitle,
                model_answer: '',
                user_answer: msgText
            })
        });
        if (evalRes.ok) {
            const fb = await evalRes.json();
            const rows = (fb.point_scores || []).map(r =>
                `<tr><td class="p-1.5 border border-slate-700">${escapeHtml(r.point)}</td><td class="p-1.5 border border-slate-700">${r.marks_awarded}/${r.marks_available}</td><td class="p-1.5 border border-slate-700">${escapeHtml(r.reason)}</td></tr>`
            ).join('');
            const tableHtml = `<div class="mb-3"><div class="font-bold text-indigo-400 mb-1">Rubric Evaluation: ${fb.score_estimate} (${fb.verdict})</div><table class="w-full text-xs"><thead><tr><th class="p-1.5 border border-slate-700">Point</th><th class="p-1.5 border border-slate-700">Score</th><th class="p-1.5 border border-slate-700">Reason</th></tr></thead><tbody>${rows}</tbody></table></div>`;
            appendMessageBubble('assistant', '', [], fb.citation_report || {}, null, tableHtml);
        }
    }

    const assistantWrap = appendMessageBubble('assistant', 'Thinking...');
    const bodyEl = assistantWrap.querySelector('.msg-body');
    const stopBtn = document.getElementById('btnStopStream');
    const sendBtn = document.getElementById('btnSendChat');
    stopBtn.classList.remove('hidden');
    sendBtn.disabled = true;

    activeAbortController = new AbortController();
    let accText = '';

    try {
        const res = await fetch('/api/chat/message', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: activeAbortController.signal,
            body: JSON.stringify({
                session_id: activeSessionId,
                message: msgText,
                subject_code: document.getElementById('chatSubject').value || null,
                mode: activeMode,
                attached_context: attachedContext,
                regenerate: isRegen,
                stream: true
            })
        });
        attachedContext = null;
        document.getElementById('attachedBadge')?.classList.add('hidden');

        if (!res.ok) {
            const err = await res.json().catch(() => ({ error: 'Request failed' }));
            bodyEl.innerHTML = `<span class="text-rose-400">${escapeHtml(err.error || 'Error')}</span>`;
            return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n\n');
            buffer = lines.pop() || '';
            for (const line of lines) {
                if (!line.startsWith('data: ')) continue;
                const ev = JSON.parse(line.slice(6));
                if (ev.type === 'session') {
                    activeSessionId = ev.session_id;
                } else if (ev.type === 'delta') {
                    accText += ev.text;
                    bodyEl.innerHTML = formatMentorMarkdown(accText);
                    document.getElementById('chatMessages').scrollTop = document.getElementById('chatMessages').scrollHeight;
                } else if (ev.type === 'done') {
                    assistantWrap.remove();
                    appendMessageBubble('assistant', ev.content, ev.sources || [], ev.citation_report || {}, ev.message_id);
                    loadSessions();
                }
            }
        }
    } catch (e) {
        if (e.name !== 'AbortError') {
            bodyEl.innerHTML = `<span class="text-rose-400">Connection interrupted: ${escapeHtml(e.message)}</span>`;
        }
    } finally {
        stopBtn.classList.add('hidden');
        sendBtn.disabled = false;
        activeAbortController = null;
    }
}

function stopStreaming() {
    activeAbortController?.abort();
}

function regenerateLast() {
    sendMessage(true);
}

async function sendFeedback(msgId, fb, btn) {
    await fetch('/api/chat/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message_id: msgId, feedback: fb })
    });
    btn.classList.add('font-bold', 'underline');
}

async function bookmarkChatMsg(msgId, btn) {
    const res = await fetch(`/api/chat/message/${msgId}/bookmark`, { method: 'POST' });
    if (res.ok) { btn.textContent = 'Bookmarked ✓'; btn.disabled = true; }
}

async function flashcardsFromMsg(msgId, btn) {
    const res = await fetch(`/api/chat/message/${msgId}/flashcards`, { method: 'POST' });
    if (res.ok) {
        const d = await res.json();
        btn.textContent = `${d.count} Cards Added ✓`;
        btn.disabled = true;
    }
}

function copyText(btn) {
    navigator.clipboard.writeText(btn.dataset.txt || '');
    btn.textContent = 'Copied ✓';
    setTimeout(() => { btn.textContent = 'Copy'; }, 1200);
}

function escapeHtml(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function escapeAttr(s) {
    return escapeHtml(s).replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
