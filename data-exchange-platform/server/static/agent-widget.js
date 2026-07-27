(function () {
  if (window.__agentWidgetLoaded) return;
  if (new URLSearchParams(window.location.search).get("embedded") === "1") return;
  window.__agentWidgetLoaded = true;

  const launcher = document.createElement("button");
  launcher.type = "button";
  launcher.id = "agent-widget-launcher";
  launcher.className = "agent-widget-launcher";
  launcher.setAttribute("aria-haspopup", "dialog");
  launcher.setAttribute("aria-expanded", "false");
  launcher.innerHTML = '<span class="agent-widget-launcher-dot"></span><span>AI 商务助手</span>';

  const overlay = document.createElement("div");
  overlay.id = "agent-widget-overlay";
  overlay.className = "agent-widget-overlay";
  overlay.hidden = true;
  overlay.innerHTML = `
    <section class="agent-widget-panel" role="dialog" aria-modal="true" aria-label="AI 商务助手">
      <header class="agent-widget-head">
        <div class="agent-widget-title"><span class="agent-widget-launcher-dot"></span>AI 商务助手 · 平台数据与脚本</div>
        <div class="agent-widget-head-actions">
          <a href="/agent" target="_blank" rel="noopener">独立打开</a>
          <button type="button" class="agent-widget-close" aria-label="关闭智能助手">×</button>
        </div>
      </header>
      <div class="agent-widget-frame-wrap">
        <div class="agent-widget-loading">正在加载智能助手…</div>
      </div>
    </section>`;

  document.body.append(launcher, overlay);
  const panel = overlay.querySelector(".agent-widget-panel");
  const frameWrap = overlay.querySelector(".agent-widget-frame-wrap");
  const closeButton = overlay.querySelector(".agent-widget-close");
  let frame = null;
  let lastFocus = null;

  function ensureFrame() {
    if (frame) return frame;
    frame = document.createElement("iframe");
    frame.className = "agent-widget-frame";
    frame.title = "AI 商务助手";
    frame.src = "/agent?embedded=1";
    frame.allow = "clipboard-write";
    frame.addEventListener("load", () => {
      const loading = frameWrap.querySelector(".agent-widget-loading");
      if (loading) loading.remove();
    }, { once: true });
    frameWrap.appendChild(frame);
    return frame;
  }

  function openAgentWidget() {
    lastFocus = document.activeElement;
    overlay.hidden = false;
    requestAnimationFrame(() => overlay.classList.add("is-open"));
    document.body.classList.add("agent-widget-open");
    launcher.setAttribute("aria-expanded", "true");
    ensureFrame();
    closeButton.focus();
  }

  function closeAgentWidget() {
    overlay.classList.remove("is-open");
    document.body.classList.remove("agent-widget-open");
    launcher.setAttribute("aria-expanded", "false");
    window.setTimeout(() => {
      overlay.hidden = true;
      if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
    }, 210);
  }

  launcher.addEventListener("click", openAgentWidget);
  closeButton.addEventListener("click", closeAgentWidget);
  overlay.addEventListener("click", event => {
    if (event.target === overlay) closeAgentWidget();
  });
  panel.addEventListener("click", event => event.stopPropagation());
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !overlay.hidden) closeAgentWidget();
  });
  window.addEventListener("message", event => {
    if (event.origin !== window.location.origin) return;
    if (event.data === "open-agent-widget") openAgentWidget();
    if (event.data === "close-agent-widget") closeAgentWidget();
  });

  window.openAgentWidget = openAgentWidget;
  window.closeAgentWidget = closeAgentWidget;
})();
