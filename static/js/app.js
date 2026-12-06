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

// Safe Markdown renderer using marked.js
function renderMarkdown(mdText) {
    if (!mdText) return '';
    if (typeof marked !== 'undefined') {
        return marked.parse(mdText);
    }
    return mdText.replace(/\n/g, '<br>');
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
