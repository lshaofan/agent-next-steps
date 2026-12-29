import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

type StepItem = {
  prompt: string;
  tag?: string;
};

type BatchStatus = "active" | "used" | "expired";
type ItemState = "idle" | "sending" | "copied" | "error";

const root = document.getElementById("app") as HTMLDivElement;

let batchId = "";
let items: StepItem[] = [];
let states: Record<number, ItemState> = {};
let errorMessages: Record<number, string> = {};
let isBusy = false;
let isDismissed = false;
let canSendMessage = true;
let verifyBeforeSend = false;
let needsTextFallback = false;
let canCallServerTools = false;
let pollTimer: number | null = null;
let checkInFlight = false;
let connected = false;
let pendingResult: unknown = null;
let isZh = (navigator.language || "").toLowerCase().startsWith("zh");

const app = new App(
  { name: "next-steps", version: "1.1.0" },
  {},
  { autoResize: true }
);

function t(zh: string, en: string): string {
  return isZh ? zh : en;
}

function normalizeClientItems(raw: unknown): StepItem[] {
  if (!Array.isArray(raw)) return [];
  const out: StepItem[] = [];
  for (const entry of raw) {
    if (typeof entry === "string" && entry.trim()) {
      out.push({ prompt: entry.trim() });
    } else if (entry && typeof entry === "object") {
      const obj = entry as Record<string, unknown>;
      const prompt = String(obj.prompt ?? obj.text ?? "").trim();
      const rawTag = String(obj.tag ?? obj.label ?? "").trim();
      if (!prompt) continue;
      const tag =
        rawTag.length > 0 &&
        rawTag.length <= 12 &&
        !/[，。：:、`.,;]/.test(rawTag)
          ? rawTag
          : undefined;
      out.push(tag ? { prompt, tag } : { prompt });
    }
    if (out.length >= 3) break;
  }
  return out;
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
}

function collapseNow(animate = false) {
  if (isDismissed && !root.hasChildNodes()) return;
  isDismissed = true;
  stopPolling();

  const finishCollapse = () => {
    root.innerHTML = "";
    items = [];
    void app.sendSizeChanged({ height: 0 }).catch(() => {});
  };

  if (animate && root.firstElementChild) {
    root.firstElementChild.classList.add("dismissing");
    window.setTimeout(finishCollapse, 150);
  } else {
    finishCollapse();
  }
}

function handleUnverifiedBatch() {
  if (!needsTextFallback) {
    collapseNow(false);
    return;
  }
  isDismissed = true;
  stopPolling();
  const list = document.createElement("ol");
  list.className = "text-fallback";
  items.forEach(({ prompt }) => {
    const line = document.createElement("li");
    line.textContent = prompt;
    list.appendChild(line);
  });
  root.replaceChildren(list);
}

async function queryBatchStatus(id: string): Promise<BatchStatus | null> {
  if (!id || !canCallServerTools) return null;
  try {
    const res = await app.callServerTool({
      name: "app_get_batch_state",
      arguments: { batchId: id },
    });
    const sc = (res as { structuredContent?: Record<string, unknown> })
      ?.structuredContent;
    const status = sc?.status;
    if (status === "active" || status === "used" || status === "expired") {
      return status;
    }
    const text = (res as { content?: Array<{ text?: string }> })?.content?.[0]
      ?.text;
    if (text) {
      const parsed = JSON.parse(text) as { status?: string };
      if (
        parsed.status === "active" ||
        parsed.status === "used" ||
        parsed.status === "expired"
      ) {
        return parsed.status;
      }
    }
  } catch {
    // Do not dismiss active chips on transient transport errors.
  }
  return null;
}

async function markBatchUsedOnServer(id: string, selectedIndex: number) {
  if (!id || !canCallServerTools) return;
  try {
    await app.callServerTool({
      name: "app_mark_batch_used",
      arguments: { batchId: id, selectedIndex },
    });
  } catch {
    // ignore
  }
}

async function checkAlive() {
  if (isDismissed || isBusy || !batchId || !canCallServerTools || checkInFlight) {
    return;
  }
  checkInFlight = true;
  try {
    const status = await queryBatchStatus(batchId);
    if (!status && verifyBeforeSend) {
      handleUnverifiedBatch();
    } else if (status && status !== "active") {
      collapseNow(true);
    }
  } finally {
    checkInFlight = false;
  }
}

function startPolling() {
  stopPolling();
  if (isDismissed || !batchId || !canCallServerTools) return;
  pollTimer = window.setInterval(() => {
    void checkAlive();
  }, 2000);
}

async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Sandbox iframe fallback
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    return ok;
  } catch {
    return false;
  }
}

function createArrowIcon(): SVGSVGElement {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("fill", "none");
  svg.setAttribute("class", "icon-arrow");
  svg.innerHTML =
    '<path d="M4.5 11.5L11.5 4.5M11.5 4.5H6M11.5 4.5V10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>';
  return svg;
}

function createCheckIcon(): SVGSVGElement {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("fill", "none");
  svg.setAttribute("class", "icon-check");
  svg.innerHTML =
    '<path d="M3.5 8.5L6.5 11.5L12.5 4.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>';
  return svg;
}

function createCopyIcon(): SVGSVGElement {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("fill", "none");
  svg.setAttribute("class", "icon-copy");
  svg.innerHTML =
    '<rect x="5.5" y="5.5" width="7.5" height="7.5" rx="1.5" stroke="currentColor" stroke-width="1.35"/><path d="M3.5 10.5H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1h6.5a1 1 0 0 1 1 1v.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>';
  return svg;
}

async function handleSend(index: number) {
  const item = items[index];
  if (!item || isBusy || isDismissed) return;

  if (!canSendMessage) {
    await handleCopy(index);
    return;
  }

  isBusy = true;
  states[index] = "sending";
  delete errorMessages[index];
  render();

  if (batchId && canCallServerTools) {
    const latest = await queryBatchStatus(batchId);
    if ((verifyBeforeSend || latest) && latest !== "active") {
      isBusy = false;
      if (latest) collapseNow(true);
      else handleUnverifiedBatch();
      return;
    }
  }

  try {
    const res = await app.sendMessage({
      role: "user",
      content: [{ type: "text", text: item.prompt }],
    });
    if (res && res.isError) {
      isBusy = false;
      states[index] = "error";
      errorMessages[index] = t("发送未获允许", "Rejected");
      render();
      return;
    }
    await markBatchUsedOnServer(batchId, index);
    isBusy = false;
    collapseNow(true);
  } catch (err) {
    isBusy = false;
    states[index] = "error";
    errorMessages[index] =
      err instanceof Error ? err.message : t("发送失败", "Failed");
    render();
  }
}

async function handleCopy(index: number) {
  const item = items[index];
  if (!item || isDismissed) return;
  const ok = await copyToClipboard(item.prompt);
  if (ok) {
    states[index] = "copied";
    render();
    window.setTimeout(() => {
      if (!isDismissed && states[index] === "copied") {
        states[index] = "idle";
        render();
      }
    }, 1500);
  } else {
    states[index] = "error";
    errorMessages[index] = t("复制失败", "Copy failed");
    render();
  }
}

function render() {
  if (isDismissed || !items.length) {
    root.innerHTML = "";
    return;
  }

  root.innerHTML = "";
  const list = document.createElement("div");
  list.className = "chip-list";

  items.forEach((item, idx) => {
    const st = states[idx] || "idle";

    const row = document.createElement("div");
    row.className = `chip-row state-${st}${isBusy ? " is-busy" : ""}`;

    const mainBtn = document.createElement("button");
    mainBtn.type = "button";
    mainBtn.className = "chip-main";
    mainBtn.disabled = isBusy;
    mainBtn.title = canSendMessage
      ? t("点击直接发送此指令", "Click to send")
      : t("点击复制此指令", "Click to copy");
    mainBtn.addEventListener("click", () => void handleSend(idx));

    const iconWrap = document.createElement("span");
    iconWrap.className = "chip-icon";
    iconWrap.appendChild(canSendMessage ? createArrowIcon() : createCopyIcon());
    mainBtn.appendChild(iconWrap);

    if (item.tag) {
      const tagEl = document.createElement("span");
      tagEl.className = "chip-tag";
      tagEl.textContent = item.tag;
      mainBtn.appendChild(tagEl);
    }

    const textEl = document.createElement("span");
    textEl.className = "chip-text";
    textEl.textContent = item.prompt;
    mainBtn.appendChild(textEl);

    if (st === "sending") {
      const badge = document.createElement("span");
      badge.className = "chip-status";
      badge.textContent = t("发送中…", "Sending…");
      mainBtn.appendChild(badge);
    } else if (st === "error") {
      const badge = document.createElement("span");
      badge.className = "chip-status status-error";
      badge.textContent = errorMessages[idx] || t("重试", "Retry");
      mainBtn.appendChild(badge);
    }

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = `chip-copy ${st === "copied" ? "copied" : ""}`;
    copyBtn.disabled = isBusy;
    copyBtn.title =
      st === "copied"
        ? t("已复制", "Copied")
        : t("仅复制（粘贴修改后再发）", "Copy without sending");
    copyBtn.setAttribute("aria-label", t("复制指令", "Copy prompt"));
    copyBtn.appendChild(st === "copied" ? createCheckIcon() : createCopyIcon());
    copyBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      void handleCopy(idx);
    });

    row.appendChild(mainBtn);
    row.appendChild(copyBtn);
    list.appendChild(row);
  });

  root.appendChild(list);
}

function applyTheme(ctx: ReturnType<App["getHostContext"]>) {
  if (!ctx) return;
  if (typeof ctx.locale === "string" && ctx.locale) {
    isZh = ctx.locale.toLowerCase().startsWith("zh");
  }
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
    document.documentElement.dataset.theme = ctx.theme;
  }
  if (ctx.styles?.variables) {
    applyHostStyleVariables(ctx.styles.variables);
  }
}

async function processToolResult(result: unknown) {
  const sc = (result as { structuredContent?: Record<string, unknown> })
    ?.structuredContent;
  const parsedItems = normalizeClientItems(sc?.items);
  const incomingBatchId =
    typeof sc?.batchId === "string" ? sc.batchId.trim() : "";

  if (!parsedItems.length || !incomingBatchId) {
    collapseNow(false);
    return;
  }

  batchId = incomingBatchId;
  verifyBeforeSend = sc?.verifyBeforeSend === true;
  needsTextFallback = sc?.mode === "cards";
  canSendMessage = Boolean(app.getHostCapabilities()?.message);
  const status = await queryBatchStatus(incomingBatchId);
  if (batchId !== incomingBatchId) return;
  if (status && status !== "active") {
    collapseNow(false);
    return;
  }

  isDismissed = false;
  isBusy = false;
  items = parsedItems;
  if (verifyBeforeSend && !status) {
    handleUnverifiedBatch();
    return;
  }
  states = {};
  errorMessages = {};
  render();
  startPolling();
}

app.ontoolresult = (result) => {
  if (!connected) {
    pendingResult = result;
    return;
  }
  void processToolResult(result);
};

app.onhostcontextchanged = (ctx) => {
  applyTheme(ctx);
};

window.addEventListener("focus", () => {
  void checkAlive();
});

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    void checkAlive();
  }
});

async function init() {
  try {
    await app.connect();
    connected = true;
    applyTheme(app.getHostContext());
    const caps = app.getHostCapabilities();
    canCallServerTools = Boolean(caps?.serverTools);
    if (pendingResult !== null) {
      const r = pendingResult;
      pendingResult = null;
      await processToolResult(r);
    }
  } catch (err) {
    console.error("next-steps init failed:", err);
  }
}

void init();
