/**
 * Agent Assistant Frontend — 前端逻辑
 *
 * 功能：
 * - SSE 流式对话
 * - 会话管理（创建、切换、列表）
 * - Markdown 渲染
 * - 自动滚动、输入框自适应高度
 * - 移动端侧边栏
 */

const API_BASE = window.location.origin;

// 全局状态
let currentSessionId = null;
let isStreaming = false;
let eventSource = null;

// DOM 元素
const elements = {
    messagesContainer: document.getElementById('messages-container'),
    messageInput: document.getElementById('message-input'),
    sendBtn: document.getElementById('send-btn'),
    newChatBtn: document.getElementById('new-chat-btn'),
    sessionList: document.getElementById('session-list'),
    welcomeScreen: document.getElementById('welcome-screen'),
    chatHeaderTitle: document.getElementById('chat-header-title'),
    sidebar: document.getElementById('sidebar'),
    mobileMenuBtn: document.getElementById('mobile-menu-btn'),
    statusDot: document.getElementById('status-dot'),
    statusText: document.getElementById('status-text'),
    agentModel: document.getElementById('agent-model'),
    agentMode: document.getElementById('agent-mode'),
    settingsModel: document.getElementById('settings-model'),
    settingsThinking: document.getElementById('settings-thinking'),
    settingsEffort: document.getElementById('settings-effort'),
    settingsTemperature: document.getElementById('settings-temperature'),
    settingsMaxTokens: document.getElementById('settings-max-tokens'),
    temperatureValue: document.getElementById('temperature-value'),
    activeModelHint: document.getElementById('active-model-hint'),
    modelCostNote: document.getElementById('model-cost-note'),
    resetModelBtn: document.getElementById('reset-model-btn'),
    settingsBtn: document.getElementById('settings-btn'),
    settingsOverlay: document.getElementById('settings-overlay'),
    settingsClose: document.getElementById('settings-close'),
    apiKeyInput: document.getElementById('api-key-input'),
    saveKeyBtn: document.getElementById('save-key-btn'),
    apiKeyList: document.getElementById('api-key-list'),
    apiKeyCount: document.getElementById('api-key-count'),
    settingsMessage: document.getElementById('settings-message'),
    dashboardBtn: document.getElementById('dashboard-btn'),
    dashboardOverlay: document.getElementById('dashboard-overlay'),
    dashboardClose: document.getElementById('dashboard-close'),
};

// ===================== 初始化 =====================

document.addEventListener('DOMContentLoaded', () => {
    refreshIcons();
    initEventListeners();
    initializeModelControls();
    loadModelOptions();
    checkHealth();
    loadSessions();

    // 尝试从 URL 获取 session_id
    const urlParams = new URLSearchParams(window.location.search);
    const sid = urlParams.get('session');
    if (sid) {
        loadSession(sid);
    }
});

function refreshIcons(root = document) {
    if (!window.lucide || typeof window.lucide.createIcons !== 'function') return;
    window.lucide.createIcons({
        attrs: {
            'aria-hidden': 'true',
        },
        root,
    });
}

function initEventListeners() {
    // 发送消息
    elements.sendBtn.addEventListener('click', sendMessage);
    elements.messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    document.addEventListener('keydown', (event) => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
            event.preventDefault();
            createNewSession();
        }
    });

    // 输入框自适应高度
    elements.messageInput.addEventListener('input', autoResizeInput);

    // 新建会话
    elements.newChatBtn.addEventListener('click', createNewSession);
    elements.agentModel?.addEventListener('change', syncHeaderModelControls);
    elements.agentMode?.addEventListener('change', syncHeaderModelControls);
    [
        elements.settingsModel, elements.settingsThinking, elements.settingsEffort,
        elements.settingsTemperature, elements.settingsMaxTokens,
    ].forEach(control => control?.addEventListener('input', syncAdvancedModelControls));
    document.querySelectorAll('[data-model-preset]').forEach(button => {
        button.addEventListener('click', () => applyModelPreset(button.dataset.modelPreset));
    });
    elements.resetModelBtn?.addEventListener('click', () => applyModelPreset('economy'));
    elements.settingsBtn?.addEventListener('click', openSettings);
    elements.settingsClose?.addEventListener('click', closeSettings);
    elements.settingsOverlay?.addEventListener('click', (event) => {
        if (event.target === elements.settingsOverlay) closeSettings();
    });
    elements.saveKeyBtn?.addEventListener('click', saveApiKey);
    elements.apiKeyList?.addEventListener('click', handleApiKeyAction);
    elements.dashboardBtn?.addEventListener('click', openDashboard);
    elements.dashboardClose?.addEventListener('click', closeDashboard);
    elements.dashboardOverlay?.addEventListener('click', (event) => {
        if (event.target === elements.dashboardOverlay) closeDashboard();
    });

    // 快捷操作
    document.querySelectorAll('.quick-action-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const text = btn.dataset.query;
            if (text) {
                elements.messageInput.value = text;
                autoResizeInput();
                sendMessage();
            }
        });
    });

    // 移动端菜单
    elements.mobileMenuBtn?.addEventListener('click', () => {
        elements.sidebar.classList.toggle('open');
    });

    // 点击消息区关闭侧边栏（移动端）
    elements.messagesContainer.addEventListener('click', () => {
        if (window.innerWidth <= 768) {
            elements.sidebar.classList.remove('open');
        }
    });
}

const MODEL_CONFIG_KEY = 'agent-model-config-v1';
const MODEL_PRESETS = {
    economy: {
        model: 'deepseek-v4-flash', thinking: 'disabled',
        reasoning_effort: 'high', temperature: 0.2, max_output_tokens: 800,
    },
    balanced: {
        model: 'deepseek-v4-flash', thinking: 'enabled',
        reasoning_effort: 'high', temperature: 0.2, max_output_tokens: 1600,
    },
    deep: {
        model: 'deepseek-v4-pro', thinking: 'enabled',
        reasoning_effort: 'high', temperature: 0.15, max_output_tokens: 2000,
    },
};

function normalizeModelConfig(raw = {}) {
    const allowedModels = ['deepseek-v4-flash', 'deepseek-v4-pro'];
    const model = allowedModels.includes(raw.model) ? raw.model : 'deepseek-v4-flash';
    const thinking = raw.thinking === 'enabled' ? 'enabled' : 'disabled';
    const effort = raw.reasoning_effort === 'max' ? 'max' : 'high';
    const temperature = Math.min(2, Math.max(0, Number(raw.temperature ?? 0.2)));
    const maxTokens = Math.min(8000, Math.max(128, Number.parseInt(raw.max_output_tokens ?? 800, 10) || 800));
    return {
        model, thinking, reasoning_effort: effort,
        temperature: Math.round(temperature * 100) / 100,
        max_output_tokens: maxTokens,
    };
}

function getSavedModelConfig() {
    try {
        return normalizeModelConfig(JSON.parse(localStorage.getItem(MODEL_CONFIG_KEY) || '{}'));
    } catch (_) {
        return normalizeModelConfig(MODEL_PRESETS.economy);
    }
}

function setModelConfig(config, persist = true) {
    const safe = normalizeModelConfig(config);
    if (elements.agentModel) elements.agentModel.value = safe.model;
    if (elements.agentMode) elements.agentMode.value = safe.thinking === 'enabled' ? 'deep' : 'standard';
    if (elements.settingsModel) elements.settingsModel.value = safe.model;
    if (elements.settingsThinking) elements.settingsThinking.value = safe.thinking;
    if (elements.settingsEffort) elements.settingsEffort.value = safe.reasoning_effort;
    if (elements.settingsTemperature) elements.settingsTemperature.value = String(safe.temperature);
    if (elements.settingsMaxTokens) elements.settingsMaxTokens.value = String(safe.max_output_tokens);
    if (elements.temperatureValue) elements.temperatureValue.textContent = safe.temperature.toFixed(2);
    const modelLabel = safe.model === 'deepseek-v4-pro' ? 'V4 Pro' : 'V4 Flash';
    const thinkingLabel = safe.thinking === 'enabled' ? `思考 ${safe.reasoning_effort}` : '快速回答';
    if (elements.activeModelHint) {
        elements.activeModelHint.textContent = `${modelLabel} · ${thinkingLabel} · 最多 ${safe.max_output_tokens} tokens`;
    }
    if (elements.modelCostNote) {
        elements.modelCostNote.textContent = safe.model === 'deepseek-v4-pro'
            ? 'Pro 适合复杂商务推演，输出成本约为 Flash 的 3.1 倍。'
            : 'Flash 适合日常检索与工具调用，建议作为默认模型。';
    }
    if (persist) localStorage.setItem(MODEL_CONFIG_KEY, JSON.stringify(safe));
    return safe;
}

function initializeModelControls() {
    const saved = getSavedModelConfig();
    const legacyMode = localStorage.getItem('agent-mode');
    if (!localStorage.getItem(MODEL_CONFIG_KEY) && legacyMode === 'deep') {
        setModelConfig(MODEL_PRESETS.deep);
    } else {
        setModelConfig(saved);
    }
}

function currentModelConfig() {
    return normalizeModelConfig({
        model: elements.agentModel?.value,
        thinking: elements.agentMode?.value === 'deep' ? 'enabled' : 'disabled',
        reasoning_effort: elements.settingsEffort?.value,
        temperature: elements.settingsTemperature?.value,
        max_output_tokens: elements.settingsMaxTokens?.value,
    });
}

function syncHeaderModelControls() {
    const current = getSavedModelConfig();
    setModelConfig({
        ...current,
        model: elements.agentModel?.value,
        thinking: elements.agentMode?.value === 'deep' ? 'enabled' : 'disabled',
    });
}

function syncAdvancedModelControls() {
    setModelConfig({
        model: elements.settingsModel?.value,
        thinking: elements.settingsThinking?.value,
        reasoning_effort: elements.settingsEffort?.value,
        temperature: elements.settingsTemperature?.value,
        max_output_tokens: elements.settingsMaxTokens?.value,
    });
}

function applyModelPreset(name) {
    setModelConfig(MODEL_PRESETS[name] || MODEL_PRESETS.economy);
}

async function loadModelOptions() {
    try {
        const response = await fetch(`${API_BASE}/api/agent/model-options`);
        if (!response.ok) return;
        const data = await response.json();
        (data.presets || []).forEach(preset => {
            if (MODEL_PRESETS[preset.id]) MODEL_PRESETS[preset.id] = normalizeModelConfig(preset);
        });
    } catch (_) {
        // Static safe defaults keep the control usable while the health endpoint recovers.
    }
}

// ===================== 会话管理 =====================

async function createNewSession() {
    try {
        const res = await fetch(`${API_BASE}/api/agent/session`, { method: 'POST' });
        const data = await res.json();
        if (data.session_id) {
            currentSessionId = data.session_id;
            updateUrlSession(currentSessionId);
            clearMessages();
            showWelcome();
            loadSessions();
            updateSessionActiveState();
        }
    } catch (e) {
        console.error('创建会话失败:', e);
        showError('创建会话失败，请刷新页面重试');
    }
}

async function loadSessions() {
    try {
        const res = await fetch(`${API_BASE}/api/agent/sessions`);
        const data = await res.json();
        renderSessionList(data.sessions || []);
    } catch (e) {
        console.error('加载会话列表失败:', e);
    }
}

function renderSessionList(sessions) {
    if (!sessions.length) {
        elements.sessionList.innerHTML = '<div style="padding: 20px; text-align: center; color: var(--text-muted); font-size: 13px;">暂无会话</div>';
        return;
    }

    elements.sessionList.innerHTML = sessions.map(s => {
        const isActive = s.session_id === currentSessionId;
        const time = formatTime(s.updated_at);
        return `
            <div class="session-item ${isActive ? 'active' : ''}" data-sid="${s.session_id}">
                <span class="icon"><i data-lucide="message-square-text"></i></span>
                <span class="title">会话 ${s.session_id.slice(0, 8)}</span>
                <span class="time">${time}</span>
            </div>
        `;
    }).join('');
    refreshIcons(elements.sessionList);

    // 绑定点击事件
    elements.sessionList.querySelectorAll('.session-item').forEach(item => {
        item.addEventListener('click', () => {
            const sid = item.dataset.sid;
            loadSession(sid);
        });
    });
}

async function loadSession(sessionId) {
    currentSessionId = sessionId;
    updateUrlSession(sessionId);
    updateSessionActiveState();

    try {
        const res = await fetch(`${API_BASE}/api/agent/history?session_id=${sessionId}`);
        const data = await res.json();

        clearMessages();

        if (data.messages && data.messages.length > 0) {
            hideWelcome();
            data.messages.forEach(msg => {
                appendMessage(msg.role, msg.content);
            });
            scrollToBottom();
        } else {
            showWelcome();
        }
    } catch (e) {
        console.error('加载会话历史失败:', e);
        showError('加载历史消息失败');
    }
}

function updateSessionActiveState() {
    elements.sessionList.querySelectorAll('.session-item').forEach(item => {
        item.classList.toggle('active', item.dataset.sid === currentSessionId);
    });
}

function updateUrlSession(sessionId) {
    const url = new URL(window.location);
    if (sessionId) {
        url.searchParams.set('session', sessionId);
    } else {
        url.searchParams.delete('session');
    }
    window.history.replaceState({}, '', url);
}

// ===================== 消息发送与接收 =====================

async function sendMessage() {
    const text = elements.messageInput.value.trim();
    if (!text || isStreaming) return;

    // 确保有会话
    if (!currentSessionId) {
        await createNewSession();
    }

    // 添加用户消息到界面
    appendMessage('user', text);
    elements.messageInput.value = '';
    autoResizeInput();
    hideWelcome();
    scrollToBottom();

    // 显示 AI 正在输入指示器
    const typingId = showTypingIndicator();
    isStreaming = true;
    elements.sendBtn.disabled = true;

    try {
        // 使用 SSE 流式输出
        await streamChat(text);
    } catch (e) {
        console.error('对话错误:', e);
        hideTypingIndicator(typingId);
        showError('对话服务暂时不可用，请稍后重试');
    } finally {
        isStreaming = false;
        elements.sendBtn.disabled = false;
        hideTypingIndicator(typingId);
        loadSessions(); // 更新会话列表时间
    }
}

function streamChat(message) {
    return new Promise((resolve, reject) => {
        const url = `${API_BASE}/api/agent/chat/stream`;
        const modelConfig = currentModelConfig();

        // 使用 fetch + ReadableStream 实现 SSE（兼容性更好）
        fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: message,
                session_id: currentSessionId,
                mode: modelConfig.thinking === 'enabled' ? 'deep' : 'standard',
                model: modelConfig.model,
                thinking: modelConfig.thinking,
                reasoning_effort: modelConfig.reasoning_effort,
                temperature: modelConfig.temperature,
                max_output_tokens: modelConfig.max_output_tokens,
            }),
        }).then(response => {
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            let assistantMessageEl = null;
            let assistantContent = '';
            let wasTruncated = false;

            function read() {
                reader.read().then(({ done, value }) => {
                    if (done) {
                        resolve();
                        return;
                    }

                    buffer += decoder.decode(value, { stream: true });
                    const lines = buffer.split('\n');
                    buffer = lines.pop(); // 保留不完整的行

                    for (const line of lines) {
                        const trimmed = line.trim();
                        if (!trimmed.startsWith('data: ')) continue;

                        const dataStr = trimmed.slice(6);
                        if (dataStr === '[DONE]') {
                            if (wasTruncated && assistantMessageEl) addContinueButton(assistantMessageEl);
                            resolve();
                            return;
                        }

                        try {
                            const data = JSON.parse(dataStr);
                            handleStreamData(data, assistantMessageEl, assistantContent);

                            if (data.type === 'content') {
                                if (!assistantMessageEl) {
                                    assistantMessageEl = appendMessage('assistant', '');
                                }
                                assistantContent += data.content;
                                if (data.truncated) wasTruncated = true;
                                updateMessageContent(assistantMessageEl, assistantContent);
                                scrollToBottom();
                            } else if (data.type === 'tool_calls') {
                                // 显示工具调用指示
                                if (!assistantMessageEl) {
                                    assistantMessageEl = appendMessage('assistant', '');
                                }
                                showToolCallIndicator(assistantMessageEl, data.tools || []);
                            } else if (data.type === 'error') {
                                showError(data.content);
                            }
                        } catch (e) {
                            // 忽略解析失败的行
                        }
                    }

                    read();
                }).catch(reject);
            }

            read();
        }).catch(reject);
    });
}

function handleStreamData(data, assistantMessageEl, assistantContent) {
    // 流数据处理已在 streamChat 中完成
}

function addContinueButton(messageElement) {
    if (messageElement.querySelector('.continue-btn')) return;
    const button = document.createElement('button');
    button.className = 'continue-btn';
    button.type = 'button';
    button.textContent = '继续完成';
    button.addEventListener('click', () => {
        elements.messageInput.value = '请从截断处继续，只补充尚未完成的部分，并用“完整收尾”结束。';
        autoResizeInput();
        sendMessage();
    });
    messageElement.appendChild(button);
}

// ===================== 界面渲染 =====================

function appendMessage(role, content) {
    const div = document.createElement('div');
    div.className = `message ${role}`;
    div.innerHTML = `
        <div class="message-avatar"><i data-lucide="${role === 'user' ? 'user-round' : 'sparkles'}"></i></div>
        <div class="message-content">${renderContent(content)}</div>
    `;
    elements.messagesContainer.appendChild(div);
    refreshIcons(div);
    const contentEl = div.querySelector('.message-content');
    syncMessageLayout(contentEl);
    return contentEl;
}

function updateMessageContent(el, content) {
    disposeCharts(el);
    el.innerHTML = renderContent(content);
    syncMessageLayout(el);
}

function syncMessageLayout(el) {
    const hasRichContent = Boolean(el.querySelector('.report-heading, .agent-chart-placeholder'));
    el.classList.toggle('report-message', hasRichContent);
    hydrateCharts(el);
}

function showToolCallIndicator(el, tools) {
    disposeCharts(el);
    el.replaceChildren();
    const indicator = document.createElement('div');
    indicator.className = 'tool-call-indicator';
    const spinner = document.createElement('div');
    spinner.className = 'spinner';
    const label = document.createElement('span');
    label.textContent = `正在查询：${tools.map(item => String(item).slice(0, 80)).join('、') || '平台数据'}`;
    indicator.append(spinner, label);
    el.appendChild(indicator);
}

let markdownRenderer;
const chartInstances = new WeakMap();

function chartText(value, limit = 160) {
    return String(value || '')
        .replace(/[\u0000-\u001f\u007f]/g, ' ')
        .replace(/\s+/g, ' ')
        .trim()
        .slice(0, limit);
}

function chartNumber(value) {
    const number = Number(value);
    return Number.isFinite(number) && Math.abs(number) <= 1e15 ? number : null;
}

function sanitizeChartSpec(input) {
    if (!input || typeof input !== 'object' || Number(input.version) !== 1) return null;
    const type = chartText(input.type, 24);
    if (!['bar', 'line', 'price_range'].includes(type)) return null;
    const spec = {
        version: 1,
        type,
        title: chartText(input.title, 80),
        subtitle: chartText(input.subtitle, 160),
        unit: chartText(input.unit, 30),
        status: input.status === 'warning' ? 'warning' : 'verified',
        footnote: chartText(input.footnote, 240),
        basis: chartText(input.basis, 240)
    };
    if (!spec.title) return null;

    if (type === 'bar' || type === 'line') {
        const labels = Array.isArray(input.labels) ? input.labels : [];
        const values = Array.isArray(input.values) ? input.values : [];
        if (labels.length !== values.length || labels.length > 12) return null;
        if ((type === 'bar' && labels.length < 3) || (type === 'line' && labels.length < 5)) return null;
        spec.labels = labels.map(item => chartText(item, 32));
        spec.values = values.map(chartNumber);
        if (spec.labels.some(item => !item) || spec.values.some(item => item === null || item < 0)) return null;
        const total = spec.values.reduce((sum, value) => sum + value, 0);
        if (total < 10) return null;
        if (type === 'bar') {
            spec.sample_size = chartNumber(input.sample_size);
            if (spec.sample_size === null || spec.sample_size < 20) return null;
        }
    } else {
        const data = input.data && typeof input.data === 'object' ? input.data : {};
        const low = chartNumber(data.low);
        const median = chartNumber(data.median);
        const high = chartNumber(data.high);
        const quote = data.quote === null || data.quote === undefined ? null : chartNumber(data.quote);
        if (low === null || median === null || high === null || low < 0 || !(low <= median && median <= high)) {
            return null;
        }
        spec.data = {
            low,
            median,
            high,
            quote,
            quote_label: chartText(data.quote_label || '当前报价', 40)
        };
        spec.evidence_count = chartNumber(input.evidence_count);
        spec.source_count = chartNumber(input.source_count);
        if (spec.evidence_count === null || spec.evidence_count < 3 ||
            spec.source_count === null || spec.source_count < 2) return null;
    }
    return spec;
}

function getMarkdownRenderer() {
    if (markdownRenderer !== undefined) return markdownRenderer;
    markdownRenderer = null;
    if (typeof window.markdownit !== 'function') return markdownRenderer;

    const renderer = window.markdownit({
        html: false,
        linkify: true,
        breaks: true,
        typographer: false
    });
    const defaultLinkOpen = renderer.renderer.rules.link_open || ((tokens, index, options, env, self) =>
        self.renderToken(tokens, index, options));
    renderer.renderer.rules.link_open = (tokens, index, options, env, self) => {
        const hrefIndex = tokens[index].attrIndex('href');
        const href = hrefIndex >= 0 ? tokens[index].attrs[hrefIndex][1] : '';
        if (!/^(https?:\/\/|mailto:|tel:)/i.test(href)) {
            tokens[index].attrSet('href', '#');
        }
        tokens[index].attrSet('target', '_blank');
        tokens[index].attrSet('rel', 'noopener noreferrer');
        return defaultLinkOpen(tokens, index, options, env, self);
    };
    const defaultFence = renderer.renderer.rules.fence;
    renderer.renderer.rules.fence = (tokens, index, options, env, self) => {
        if (tokens[index].info.trim() !== 'agent-chart') {
            return defaultFence(tokens, index, options, env, self);
        }
        try {
            const safeSpec = sanitizeChartSpec(JSON.parse(tokens[index].content));
            if (!safeSpec) {
                return '<div class="agent-chart-error">图表数据未达到展示基准，已自动降级。</div>';
            }
            const encoded = encodeURIComponent(JSON.stringify(safeSpec));
            return `<div class="agent-chart-placeholder" data-chart-spec="${encoded}"></div>`;
        } catch (error) {
            return '<div class="agent-chart-error">图表数据不完整，已自动降级。</div>';
        }
    };
    markdownRenderer = renderer;
    return markdownRenderer;
}

function baseChartOption(spec) {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    return {
        animation: !reducedMotion,
        animationDuration: 360,
        animationDurationUpdate: 220,
        textStyle: {
            color: '#59616c',
            fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
        },
        tooltip: {
            trigger: 'axis',
            renderMode: 'richText',
            backgroundColor: '#ffffff',
            borderColor: '#dfe2e6',
            textStyle: { color: '#2d3239' }
        }
    };
}

function buildChartOption(spec, compact = window.innerWidth <= 480) {
    const commonAxis = {
        axisLine: { lineStyle: { color: '#e1e4e8' } },
        axisTick: { show: false },
        axisLabel: { color: '#8a9099', fontSize: 11 },
        splitLine: { lineStyle: { color: 'rgba(44,50,57,.08)' } }
    };
    if (spec.type === 'bar') {
        return {
            ...baseChartOption(spec),
            grid: { left: 8, right: 18, top: 12, bottom: 8, containLabel: true },
            xAxis: { ...commonAxis, type: 'value', minInterval: 1 },
            yAxis: {
                ...commonAxis,
                type: 'category',
                inverse: true,
                data: spec.labels,
                axisLabel: { color: '#59616c', fontSize: 11, width: compact ? 68 : 92, overflow: 'truncate' },
                splitLine: { show: false }
            },
            series: [{
                name: spec.unit,
                type: 'bar',
                data: spec.values,
                barMaxWidth: 16,
                itemStyle: { color: '#df7a81', borderRadius: [0, 4, 4, 0] },
                label: { show: true, position: 'right', color: '#b94e56', fontSize: 11 }
            }]
        };
    }
    if (spec.type === 'line') {
        return {
            ...baseChartOption(spec),
            grid: { left: 10, right: 20, top: 18, bottom: 8, containLabel: true },
            xAxis: {
                ...commonAxis,
                type: 'category',
                boundaryGap: false,
                data: spec.labels,
                axisLabel: { color: '#8a9099', fontSize: 11, interval: compact ? 1 : 0 }
            },
            yAxis: { ...commonAxis, type: 'value', minInterval: 1 },
            series: [{
                name: spec.unit,
                type: 'line',
                data: spec.values,
                smooth: 0.25,
                symbol: 'circle',
                symbolSize: 7,
                lineStyle: { width: 2, color: '#df7a81' },
                itemStyle: { color: '#df7a81', borderColor: '#ffffff', borderWidth: 2 },
                areaStyle: { color: 'rgba(223,122,129,.12)' }
            }]
        };
    }

    const { low, median, high, quote, quote_label: quoteLabel } = spec.data;
    const values = [low, median, high, ...(quote === null ? [] : [quote])];
    const axisMax = Math.max(...values, 1);
    const referenceRow = quote === null ? 0 : 1;
    const series = [{
        name: '市场中位参考',
        type: 'scatter',
        data: [[median, referenceRow]],
        symbol: 'diamond',
        symbolSize: 15,
        itemStyle: { color: '#cf626a' },
        markArea: {
            silent: true,
            label: { show: !compact, color: '#8a9099', formatter: 'P25–P75参考' },
            itemStyle: { color: 'rgba(223,122,129,.14)' },
            data: [[{ xAxis: low }, { xAxis: high }]]
        },
        markLine: {
            silent: true,
            symbol: ['none', 'none'],
            label: { color: '#b94e56', formatter: `P50 ${formatChartValue(median)}` },
            lineStyle: { color: '#cf626a', type: 'dashed' },
            data: [{ xAxis: median }]
        }
    }];
    if (quote !== null) {
        series.push({
            name: quoteLabel,
            type: 'scatter',
            data: [[quote, 0]],
            symbol: 'circle',
            symbolSize: 16,
            itemStyle: { color: '#d9a24d', borderColor: '#fff4de', borderWidth: 2 },
            label: {
                show: true,
                position: 'top',
                color: '#9a6a22',
                formatter: `${quoteLabel} ${formatChartValue(quote)}`
            }
        });
    }
    return {
        ...baseChartOption(spec),
        legend: { show: false },
        grid: { left: 18, right: 24, top: 34, bottom: 22, containLabel: true },
        xAxis: {
            ...commonAxis,
            type: 'value',
            min: Math.max(0, Math.floor(Math.min(...values) * 0.75)),
            max: Math.ceil(axisMax * 1.22),
            axisLabel: { color: '#8a9099', fontSize: 11, formatter: value => formatChartValue(value) }
        },
        yAxis: {
            type: 'category',
            data: quote === null ? ['市场参考'] : [quoteLabel, '市场参考'],
            axisLine: { show: false },
            axisTick: { show: false },
            axisLabel: { color: '#59616c' }
        },
        series
    };
}

function formatChartValue(value) {
    const number = Number(value || 0);
    if (Math.abs(number) >= 10000) return `${(number / 10000).toFixed(number % 10000 ? 1 : 0)}万`;
    return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 }).format(number);
}

function hydrateCharts(root) {
    root.querySelectorAll('.agent-chart-placeholder').forEach((placeholder) => {
        if (placeholder.dataset.chartReady === '1') return;
        let spec;
        try {
            spec = sanitizeChartSpec(JSON.parse(decodeURIComponent(placeholder.dataset.chartSpec || '')));
        } catch (error) {
            spec = null;
        }
        placeholder.dataset.chartReady = '1';
        placeholder.className = 'agent-chart-card';
        placeholder.removeAttribute('data-chart-spec');

        const header = document.createElement('div');
        header.className = 'agent-chart-header';
        const heading = document.createElement('div');
        const title = document.createElement('strong');
        title.textContent = spec?.title || '可视化不可用';
        const subtitle = document.createElement('span');
        subtitle.textContent = spec
            ? [spec.subtitle, spec.unit ? `单位：${spec.unit}` : ''].filter(Boolean).join(' · ')
            : '图表数据未通过校验';
        heading.append(title, subtitle);
        const status = document.createElement('span');
        status.className = `agent-chart-status ${spec?.status === 'warning' ? 'warning' : 'verified'}`;
        status.textContent = spec?.status === 'warning' ? '谨慎解读' : '达到展示门槛';
        header.append(heading, status);
        placeholder.appendChild(header);

        const canvas = document.createElement('div');
        canvas.className = 'agent-chart-canvas';
        canvas.setAttribute('role', 'img');
        canvas.setAttribute('aria-label', `${title.textContent}。${subtitle.textContent}`);
        placeholder.appendChild(canvas);

        const footer = document.createElement('div');
        footer.className = 'agent-chart-footer';
        [spec?.footnote, spec?.basis].filter(Boolean).forEach((textValue) => {
            const item = document.createElement('p');
            item.textContent = textValue;
            footer.appendChild(item);
        });
        placeholder.appendChild(footer);

        if (!spec || typeof window.echarts !== 'object') {
            canvas.classList.add('agent-chart-fallback');
            canvas.textContent = '图表组件未加载，数据仍可通过正文和表格查看。';
            return;
        }
        const chart = window.echarts.init(canvas, null, { renderer: 'canvas' });
        let compact = canvas.clientWidth < 480;
        chart.setOption(buildChartOption(spec, compact), { notMerge: true });
        const observer = typeof ResizeObserver === 'function'
            ? new ResizeObserver(() => requestAnimationFrame(() => {
                chart.resize();
                const nextCompact = canvas.clientWidth < 480;
                if (nextCompact !== compact) {
                    compact = nextCompact;
                    chart.setOption(buildChartOption(spec, compact), { notMerge: true });
                }
            }))
            : null;
        if (observer) observer.observe(canvas);
        chartInstances.set(canvas, { chart, observer });
    });
}

function disposeCharts(root) {
    root.querySelectorAll('.agent-chart-canvas').forEach((canvas) => {
        const entry = chartInstances.get(canvas);
        if (!entry) return;
        entry.observer?.disconnect();
        entry.chart.dispose();
        chartInstances.delete(canvas);
    });
}

function enhanceRenderedContent(container) {
    const sectionClasses = new Map([
        ['执行摘要', 'report-summary'],
        ['国内 / 全球关键信号', 'report-signals'],
        ['值得跟进的机会', 'report-opportunities'],
        ['未来7天行动', 'report-actions'],
        ['待核验与数据缺口', 'report-gaps']
    ]);

    container.querySelectorAll('h2').forEach((heading) => {
        const sectionClass = sectionClasses.get(heading.textContent.trim());
        heading.classList.add('report-heading');
        if (!sectionClass) return;
        heading.classList.add(sectionClass);
        let sibling = heading.nextElementSibling;
        while (sibling && sibling.tagName !== 'H2') {
            sibling.classList.add(`${sectionClass}-content`);
            sibling = sibling.nextElementSibling;
        }
    });

    container.querySelectorAll('table').forEach((table) => {
        if (table.parentElement?.classList.contains('message-table-wrap')) return;
        const wrap = document.createElement('div');
        wrap.className = 'message-table-wrap';
        table.parentNode.insertBefore(wrap, table);
        wrap.appendChild(table);
    });

    container.querySelectorAll('p > em:only-child').forEach((note) => {
        note.parentElement.classList.add('report-footnote');
    });
}

function renderContent(content) {
    if (!content) return '';
    const renderer = getMarkdownRenderer();
    if (!renderer) return renderContentFallback(content);

    const container = document.createElement('div');
    container.innerHTML = renderer.render(String(content));
    enhanceRenderedContent(container);
    return container.innerHTML;
}

function renderContentFallback(content) {
    let html = escapeHtml(String(content));
    html = html.replace(/^###\s+(.+)$/gm, '<h3>$1</h3>');
    html = html.replace(/^##\s+(.+)$/gm, '<h2>$1</h2>');
    html = html.replace(/^#\s+(.+)$/gm, '<h1>$1</h1>');
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    return html.replace(/\n/g, '<br>');
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showTypingIndicator() {
    const id = 'typing-' + Date.now();
    const div = document.createElement('div');
    div.id = id;
    div.className = 'message assistant';
    div.innerHTML = `
        <div class="message-avatar"><i data-lucide="sparkles"></i></div>
        <div class="message-content">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    elements.messagesContainer.appendChild(div);
    refreshIcons(div);
    scrollToBottom();
    return id;
}

function hideTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function showWelcome() {
    elements.welcomeScreen.style.display = 'flex';
}

function hideWelcome() {
    elements.welcomeScreen.style.display = 'none';
}

function clearMessages() {
    // 保留 welcome screen，移除所有消息
    const messages = elements.messagesContainer.querySelectorAll('.message');
    messages.forEach((message) => {
        disposeCharts(message);
        message.remove();
    });
}

function scrollToBottom() {
    elements.messagesContainer.scrollTop = elements.messagesContainer.scrollHeight;
}

function autoResizeInput() {
    const input = elements.messageInput;
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 200) + 'px';
}

function showError(message) {
    const div = document.createElement('div');
    div.className = 'message assistant error';
    div.innerHTML = `
        <div class="message-avatar"><i data-lucide="triangle-alert"></i></div>
        <div class="message-content" style="color: var(--error);">
            ${escapeHtml(message)}
        </div>
    `;
    elements.messagesContainer.appendChild(div);
    refreshIcons(div);
    scrollToBottom();
}

// ===================== 工具函数 =====================

function formatTime(isoString) {
    if (!isoString) return '';
    const date = new Date(isoString);
    const now = new Date();
    const diff = now - date;

    if (diff < 60000) return '刚刚';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`;
    if (diff < 604800000) return `${Math.floor(diff / 86400000)}天前`;

    return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
}

async function checkHealth() {
    try {
        const res = await fetch(`${API_BASE}/api/agent/health`);
        const data = await res.json();
        if (data.api_key_configured) {
            elements.statusDot.classList.remove('offline');
            elements.statusText.textContent = 'AI 服务在线';
        } else {
            elements.statusDot.classList.add('offline');
            elements.statusText.textContent = 'API Key 未配置';
        }
    } catch (e) {
        elements.statusDot.classList.add('offline');
        elements.statusText.textContent = '服务离线';
    }
}

// ===================== 本机设置与额度 =====================

async function openSettings() {
    elements.settingsOverlay.hidden = false;
    elements.settingsMessage.textContent = '';
    elements.apiKeyInput.value = '';
    await Promise.all([loadUsage(), loadApiKeys()]);
    elements.apiKeyInput.focus();
}

function closeSettings() {
    elements.settingsOverlay.hidden = true;
    elements.apiKeyInput.value = '';
}

async function loadUsage() {
    try {
        const response = await fetch(`${API_BASE}/api/agent/usage`);
        const data = await response.json();
        document.getElementById('usage-calls').textContent = `${data.today.api_calls} / ${data.limits.daily_calls}`;
        document.getElementById('usage-tokens').textContent = `${formatNumber(data.today.input_tokens + data.today.output_tokens)}`;
        document.getElementById('usage-cost').textContent = `¥${Number(data.month.estimated_cost_cny).toFixed(4)}`;
        document.getElementById('usage-limit').textContent = `¥${Number(data.limits.monthly_budget_cny).toFixed(0)}`;
    } catch (error) {
        elements.settingsMessage.textContent = '额度数据加载失败';
    }
}

async function saveApiKey() {
    const apiKey = elements.apiKeyInput.value.trim();
    if (!apiKey) {
        elements.settingsMessage.textContent = '请填写新的 API Key';
        return;
    }
    elements.saveKeyBtn.disabled = true;
    elements.settingsMessage.textContent = '正在安全保存…';
    try {
        const response = await fetch(`${API_BASE}/api/agent/settings/api-key`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: apiKey }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || '保存失败');
        elements.apiKeyInput.value = '';
        renderApiKeys(data.keys || []);
        elements.settingsMessage.textContent = '密钥已保存，并设为当前使用项';
        await checkHealth();
    } catch (error) {
        elements.settingsMessage.textContent = error.message || '密钥保存失败';
    } finally {
        elements.saveKeyBtn.disabled = false;
    }
}

async function loadApiKeys() {
    try {
        elements.apiKeyList.innerHTML = '<div class="key-list-loading">正在读取本机密钥…</div>';
        const response = await fetch(`${API_BASE}/api/agent/settings/api-keys`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || '密钥列表加载失败');
        renderApiKeys(data.keys || []);
    } catch (error) {
        elements.apiKeyList.innerHTML = `<div class="key-list-error">${escapeHtml(error.message || '密钥列表加载失败')}</div>`;
        elements.apiKeyCount.textContent = '--';
    }
}

function renderApiKeys(keys) {
    elements.apiKeyCount.textContent = `${keys.length} 个`;
    if (!keys.length) {
        elements.apiKeyList.innerHTML = `
            <div class="key-list-empty">
                <i data-lucide="key-round"></i>
                <div><strong>还没有保存密钥</strong><span>在下方添加后，会在这里显示脱敏信息。</span></div>
            </div>
        `;
        refreshIcons(elements.apiKeyList);
        return;
    }
    elements.apiKeyList.innerHTML = keys.map(key => `
        <article class="api-key-item${key.active ? ' active' : ''}" data-key-id="${escapeHtml(key.id)}">
            <div class="api-key-symbol"><i data-lucide="key-round"></i></div>
            <div class="api-key-copy">
                <div class="api-key-title">
                    <strong>${escapeHtml(key.masked)}</strong>
                    ${key.active ? '<span class="active-key-badge">当前使用</span>' : ''}
                </div>
                <span>保存于 ${formatKeyDate(key.created_at)}</span>
            </div>
            <div class="api-key-actions">
                ${key.active ? '' : `<button type="button" class="key-use-btn" data-key-action="activate" data-key-id="${escapeHtml(key.id)}">设为使用</button>`}
                <button type="button" class="key-delete-btn" data-key-action="delete" data-key-id="${escapeHtml(key.id)}" aria-label="删除密钥 ${escapeHtml(key.masked)}" title="删除密钥">
                    <i data-lucide="trash-2"></i>
                </button>
            </div>
        </article>
    `).join('');
    refreshIcons(elements.apiKeyList);
}

function formatKeyDate(value) {
    if (!value) return '未知时间';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '未知时间';
    return new Intl.DateTimeFormat('zh-CN', {
        year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit',
    }).format(date);
}

async function handleApiKeyAction(event) {
    const button = event.target.closest('[data-key-action]');
    if (!button) return;
    const keyId = button.dataset.keyId;
    const action = button.dataset.keyAction;
    if (!keyId || !action) return;
    if (action === 'delete') {
        const masked = button.closest('.api-key-item')?.querySelector('.api-key-title strong')?.textContent || '该密钥';
        if (!window.confirm(`确定删除 ${masked}？此操作不会影响其他已保存密钥。`)) return;
    }
    setKeyListBusy(true);
    elements.settingsMessage.textContent = action === 'activate' ? '正在切换密钥…' : '正在删除密钥…';
    try {
        const endpoint = action === 'activate'
            ? `${API_BASE}/api/agent/settings/api-keys/${encodeURIComponent(keyId)}/active`
            : `${API_BASE}/api/agent/settings/api-keys/${encodeURIComponent(keyId)}`;
        const response = await fetch(endpoint, { method: action === 'activate' ? 'PUT' : 'DELETE' });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || '操作失败');
        renderApiKeys(data.keys || []);
        elements.settingsMessage.textContent = action === 'activate' ? '已切换当前使用密钥' : '密钥已删除';
        await checkHealth();
    } catch (error) {
        elements.settingsMessage.textContent = error.message || '密钥操作失败';
    } finally {
        setKeyListBusy(false);
    }
}

function setKeyListBusy(busy) {
    elements.apiKeyList.querySelectorAll('button').forEach(button => {
        button.disabled = busy;
    });
}

function formatNumber(value) {
    return new Intl.NumberFormat('zh-CN').format(Number(value || 0));
}

// ===================== 7日产业情报看板 =====================

async function openDashboard() {
    elements.dashboardOverlay.hidden = false;
    document.getElementById('dashboard-summary').innerHTML = '<div class="dashboard-loading">正在整理近7日数据…</div>';
    try {
        const response = await fetch(`${API_BASE}/api/agent/dashboard?hours=168`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || '看板加载失败');
        renderDashboard(data);
    } catch (error) {
        document.getElementById('dashboard-summary').innerHTML = `<div class="dashboard-error">${escapeHtml(error.message || '看板加载失败')}</div>`;
    }
}

function closeDashboard() {
    elements.dashboardOverlay.hidden = true;
}

function renderDashboard(data) {
    const summaryItems = [
        ['7日资讯', data.summary.news],
        ['商务机会', data.summary.opportunities],
        ['数据产品', data.summary.catalog_items],
        ['开放告警', data.summary.open_alerts],
    ];
    document.getElementById('dashboard-summary').innerHTML = summaryItems.map(([label, value]) => `
        <div><span>${escapeHtml(label)}</span><strong>${formatNumber(value)}</strong></div>
    `).join('');

    document.getElementById('signal-chart-title').textContent = `产业信号强度（最新${formatNumber(data.signal_sample_size)}条样本）`;
    renderBars('signal-chart', data.signals || [], item => item.name, item => item.count);
    const typeNames = {
        buyer_signal: '买方需求', policy_window: '政策窗口',
        benchmark_product: '对标产品', industry_signal: '产业信号',
    };
    const opportunityRows = Object.entries(data.opportunity_types || {}).map(([name, count]) => ({ name: typeNames[name] || name, count }));
    renderBars('opportunity-chart', opportunityRows, item => item.name, item => item.count);

    const scopes = data.news_scope || {};
    const globalCount = Number(scopes.global || 0);
    const domesticCount = Object.entries(scopes).reduce((sum, [scope, count]) => scope === 'global' ? sum : sum + Number(count || 0), 0);
    const scopeTotal = Math.max(globalCount + domesticCount, 1);
    const globalPercent = Math.round(globalCount / scopeTotal * 100);
    const authoritative = Object.entries(data.authority || {}).reduce((sum, [authority, count]) =>
        ['government', 'international', 'platform'].includes(authority) ? sum + Number(count || 0) : sum, 0);
    document.getElementById('scope-chart').innerHTML = `
        <div class="scope-donut" style="--global-share:${globalPercent * 3.6}deg"><div><strong>${globalPercent}%</strong><span>全球</span></div></div>
        <div class="scope-legend">
            <div><i class="domestic"></i>国内 <strong>${formatNumber(domesticCount)}</strong></div>
            <div><i class="global"></i>全球 <strong>${formatNumber(globalCount)}</strong></div>
            <div><i class="authority"></i>权威来源 <strong>${formatNumber(authoritative)}</strong></div>
        </div>`;

    const health = data.source_health || {};
    const sourceTotal = Math.max(Number(health.fresh || 0) + Number(health.stale || 0) + Number(health.never || 0), 1);
    document.getElementById('health-chart').innerHTML = `
        <div class="health-stack">
            <span class="fresh" style="width:${Number(health.fresh || 0) / sourceTotal * 100}%"></span>
            <span class="stale" style="width:${Number(health.stale || 0) / sourceTotal * 100}%"></span>
            <span class="never" style="width:${Number(health.never || 0) / sourceTotal * 100}%"></span>
        </div>
        <div class="health-legend">
            <span>新鲜 ${formatNumber(health.fresh)}</span><span>过期 ${formatNumber(health.stale)}</span><span>未运行 ${formatNumber(health.never)}</span>
        </div>
        <div class="run-stats">成功运行 ${formatNumber(health.successful_runs)} · 失败 ${formatNumber(health.failed_runs)}</div>`;

    document.getElementById('news-timeline').innerHTML = (data.latest || []).slice(0, 8).map(item => {
        const link = safeExternalUrl(item.url);
        const date = item.published_at || item.captured_at;
        return `<div class="timeline-item">
            <span class="timeline-dot"></span>
            <div><div class="timeline-meta">${escapeHtml(formatDashboardDate(date))} · ${escapeHtml(item.scope === 'global' ? '全球' : '国内')} · 证据 ${formatNumber(item.evidence_score || 0)}</div>
            ${link ? `<a href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title || '未命名资讯')}</a>` : `<strong>${escapeHtml(item.title || '未命名资讯')}</strong>`}
            <div class="timeline-source">${escapeHtml(item.source_name || item.authority || '未知来源')}</div></div>
        </div>`;
    }).join('') || '<div class="dashboard-empty">近7日暂无资讯</div>';

    document.getElementById('opportunity-list').innerHTML = (data.top_opportunities || []).map((item, index) => {
        const link = safeExternalUrl(item.source_url);
        return `<div class="visual-opportunity">
            <div class="visual-rank">${index + 1}</div>
            <div><div class="visual-score">${formatNumber(item.score)}分 · ${escapeHtml(typeNames[item.opportunity_type] || item.opportunity_type || '机会')}</div>
            ${link ? `<a href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>` : `<strong>${escapeHtml(item.title)}</strong>`}
            <div>${escapeHtml(item.buyer || item.provider || item.source_name || '')}</div></div>
        </div>`;
    }).join('') || '<div class="dashboard-empty">暂无高分商务机会</div>';

    document.getElementById('dashboard-foot').textContent = `数据生成时间：${formatDashboardDate(data.generated_at)}。图表为确定性统计，不消耗模型额度。`;
}

function renderBars(elementId, rows, labelOf, valueOf) {
    const element = document.getElementById(elementId);
    const maxValue = Math.max(...rows.map(row => Number(valueOf(row) || 0)), 1);
    element.innerHTML = rows.map(row => {
        const value = Number(valueOf(row) || 0);
        return `<div class="bar-row"><span>${escapeHtml(labelOf(row))}</span><div><i style="width:${value / maxValue * 100}%"></i></div><strong>${formatNumber(value)}</strong></div>`;
    }).join('') || '<div class="dashboard-empty">暂无数据</div>';
}

function safeExternalUrl(value) {
    try {
        const parsed = new URL(value);
        return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : '';
    } catch (_) {
        return '';
    }
}

function formatDashboardDate(value) {
    if (!value) return '时间待核验';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value).slice(0, 16);
    return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
}
