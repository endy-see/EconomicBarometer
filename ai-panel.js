/**
 * AI research assistant panel for Finance Fabric.
 * Supports one-click structured analysis + contextual follow-up Q&A per selected item.
 */

const md = window.markdownit ? window.markdownit({ breaks: true, linkify: false }) : null;

function renderSafeMarkdown(text) {
  if (md && window.DOMPurify) {
    return window.DOMPurify.sanitize(md.render(text || ''));
  }
  const div = document.createElement('div');
  div.textContent = text || '';
  return div.innerHTML;
}

export function createAiPanel({
  analyzeBtn,
  analysisBox,
  chatMessages,
  chatForm,
  chatInput,
  chatSubmit,
  modelHint,
}) {
  const memory = new Map();
  let currentTarget = null;
  let busy = false;

  function targetKey(target) {
    return `${target.domain}:${target.category}:${target.id}`;
  }

  function getState(target) {
    const key = targetKey(target);
    if (!memory.has(key)) {
      memory.set(key, { analysis: null, model: null, messages: [] });
    }
    return memory.get(key);
  }

  function renderCurrent() {
    if (!currentTarget) return;
    const state = getState(currentTarget);
    if (state.analysis) {
      analysisBox.innerHTML = renderSafeMarkdown(state.analysis);
    } else {
      analysisBox.innerHTML =
        '<p class="ai-placeholder">点击「一键 AI 解读」获取针对当前指标/标的的结构化分析，或在下方直接追问。</p>';
    }

    chatMessages.innerHTML = '';
    for (const msg of state.messages) {
      const bubble = document.createElement('div');
      bubble.className = `message ${msg.role}`;
      if (msg.role === 'assistant') {
        bubble.innerHTML = renderSafeMarkdown(msg.content);
      } else {
        bubble.textContent = msg.content;
      }
      chatMessages.appendChild(bubble);
    }
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function setBusy(flag, label) {
    busy = flag;
    analyzeBtn.disabled = flag;
    chatSubmit.disabled = flag;
    analyzeBtn.textContent = flag && label === 'analyze' ? '正在解读…' : '一键 AI 解读';
    chatSubmit.textContent = flag && label === 'chat' ? '思考中…' : '发送';
  }

  analyzeBtn.addEventListener('click', async () => {
    if (!currentTarget || busy) return;
    const targetSnapshot = { ...currentTarget };
    const state = getState(targetSnapshot);
    setBusy(true, 'analyze');
    analysisBox.innerHTML = '<p class="ai-placeholder">正在调用大模型生成深度解读…</p>';
    try {
      const resp = await fetch('/api/ai/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(targetSnapshot),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || 'AI 解读请求失败。');
      state.analysis = data.analysis;
      state.model = data.model;
      if (data.model) modelHint.textContent = `当前模型：${data.model}`;
      if (currentTarget && targetKey(currentTarget) === targetKey(targetSnapshot)) {
        renderCurrent();
      }
    } catch (err) {
      if (currentTarget && targetKey(currentTarget) === targetKey(targetSnapshot)) {
        analysisBox.innerHTML = `<p class="ai-error">${err.message}</p>`;
      }
    } finally {
      setBusy(false);
    }
  });

  chatForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!currentTarget || busy) return;
    const question = chatInput.value.trim();
    if (!question) return;
    const targetSnapshot = { ...currentTarget };
    const state = getState(targetSnapshot);
    state.messages.push({ role: 'user', content: question });
    chatInput.value = '';
    renderCurrent();

    setBusy(true, 'chat');
    try {
      const resp = await fetch('/api/ai/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...targetSnapshot,
          question,
          history: state.messages.slice(0, -1),
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || 'AI 追问请求失败。');
      state.messages.push({ role: 'assistant', content: data.reply });
      if (data.model) modelHint.textContent = `当前模型：${data.model}`;
      if (currentTarget && targetKey(currentTarget) === targetKey(targetSnapshot)) {
        renderCurrent();
      }
    } catch (err) {
      state.messages.push({ role: 'assistant', content: `请求失败：${err.message}` });
      if (currentTarget && targetKey(currentTarget) === targetKey(targetSnapshot)) {
        renderCurrent();
      }
    } finally {
      setBusy(false);
    }
  });

  return {
    setTarget(target) {
      currentTarget = target;
      renderCurrent();
    },
    setModelInfo(health) {
      if (health.configured) {
        modelHint.textContent = `已连接模型：${health.model}（来源：${health.configSource}）`;
      } else {
        modelHint.textContent = '尚未检测到可用 LLM 配置，请检查 .env';
      }
    },
  };
}
