/* First-party static UI: no CDN dependencies, persistent token storage, or arbitrary script execution. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const state = { token: "", catalog: null, config: null, public: false, currentJob: "", lastActivity: 0 };
  let selectedPrompt = null;
  let promptTab = "overview";
  let sessionTimer, runController, resultVersion = 0;
  const newJobId = () => crypto.randomUUID().replaceAll("-", "");
  function clearResult() {
    resultVersion += 1;
    $("output-content").hidden = true;
    $("output-empty").hidden = false;
    $("result-text").textContent = "";
    ["result-provider", "result-attempts", "result-latency", "result-cost", "result-validation", "result-usage", "result-notes", "result-trace"].forEach((id) => { $(id).textContent = ""; });
    $("run-state").textContent = "READY";
  }
  function expireSession(notifyServer = true) {
    if (state.public && state.token && notifyServer) {
      void call("/api/session/end", { method: "POST", body: "{}" }).catch(() => {});
    }
    if (runController) runController.abort();
    for (const run of Object.values(caseRuns)) {
      if (run.controller) run.controller.abort();
      run.outputs = [];
      run.conversation = [];
      run.civicTurns = [];
      run.forgeDraft = "";
      run.buddyDraft = "";
      run.input = "";
      run.draft = ""; run.source = ""; run.sourceDraft = ""; run.question = ""; run.expression = ""; run.datasetId = ""; run.validation = ""; run.offlineOutput = ""; run.displays = []; run.practice = ""; run.key = ""; run.live = false; run.liveDraft = false;
    }
    if (state.public) state.token = "";
    state.currentJob = "";
    $("openrouter-key").value = "";
    document.querySelectorAll(".case-api-key").forEach((input) => { input.value = ""; });
    $("example-input").value = "";
    $("char-count").textContent = "0";
    clearResult();
    if ($("cases").classList.contains("active")) renderCases();
    showToast(state.public ? "Session expired. Reload to start a new session." : "Session expired. Enter your OpenRouter key again.");
  }
  function touchSession() {
    clearTimeout(sessionTimer);
    sessionTimer = setTimeout(expireSession, 30 * 60 * 1000);
    if (state.public && state.token && Date.now() - state.lastActivity > 60000) {
      state.lastActivity = Date.now();
      void call("/api/activity", { method: "POST", body: "{}" }).catch(() => {});
    }
  }
  ["pointerdown", "keydown"].forEach((event) => document.addEventListener(event, touchSession));
  touchSession();
  const titles = { overview: "Overview", patterns: "Pattern library", sdk: "Python SDK", cases: "Case studies", playground: "Playground" };
  const format = (value) => value == null ? "N/A" : String(value);
  const tidy = (id) => id.replaceAll("_", " ").replace(/\b\w/g, (s) => s.toUpperCase());

  function element(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  }
  function clear(node) { node.replaceChildren(); }
  function renderPromptReview(target, analysis) {
    clear(target);
    const score = element("div", "forge-score");
    score.append(element("span", "tiny-label", "COMPLETENESS SCORE"), element("strong", "", `${analysis.score} / 100`));
    const issueList = element("div", "forge-issues");
    analysis.issues.forEach((issue) => {
      const card = element("article", "forge-issue"); const heading = element("div", "forge-issue-heading");
      heading.append(element("strong", "", issue.title), element("span", `forge-severity severity-${issue.severity}`, issue.severity));
      card.append(heading, element("p", "", issue.description)); issueList.append(card);
    });
    if (!analysis.issues.length) issueList.append(element("p", "helper", "No issues identified."));
    const suggestions = element("ul", "forge-list"); analysis.suggestions.forEach((text) => suggestions.append(element("li", "", text)));
    const improved = element("div", "forge-improved");
    const improvedHeader = element("div", "forge-improved-header");
    const copy = element("button", "secondary-button", "Copy prompt"); copy.type = "button";
    copy.addEventListener("click", async () => { try { await navigator.clipboard.writeText(analysis.improvedPrompt); showToast("Prompt copied."); } catch { showToast("Copy unavailable. Select the prompt to copy it."); } });
    improvedHeader.append(element("h3", "", "Improved prompt"), copy);
    improved.append(improvedHeader, element("p", "", analysis.improvedPrompt));
    const changes = element("div", "forge-changes");
    analysis.explanation.forEach((item) => { const entry = element("div", "forge-change"); entry.append(element("strong", "", item.change), element("p", "", item.reason)); changes.append(entry); });
    target.append(score, element("h3", "", "Issues to review"), issueList, element("h3", "", "Suggestions"), suggestions, improved, element("h3", "", "Why these changes?"), changes, element("p", "helper", "Review the proposed details and assumptions before using this prompt."));
  }
  function renderCivicMessages(target, messages) {
    clear(target);
    for (const message of messages) {
      const row = element("div", `civic-message ${message.role === "user" ? "is-user" : "is-assistant"}`);
      const heading = element("div", "civic-message-heading");
      heading.append(element("strong", "", message.role === "user" ? "You" : "CitizenAssist"));
      if (message.role === "assistant" && message.metadata) {
        const details = element("details", "civic-metadata");
        const toggle = element("summary", "", "ⓘ"); toggle.setAttribute("aria-label", "Show response metadata"); toggle.title = "Response metadata";
        const data = element("pre", "response-text"); data.textContent = JSON.stringify(message.metadata, null, 2);
        details.append(toggle, data); heading.append(details);
      }
      row.append(heading, element("p", "", message.text)); target.append(row);
    }
  }
  function appendInline(parent, text) {
    const tokens = /(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g;
    let start = 0;
    for (const match of text.matchAll(tokens)) {
      parent.append(document.createTextNode(text.slice(start, match.index)));
      const token = match[0];
      if (token.startsWith("`")) parent.append(element("code", "", token.slice(1, -1)));
      else if (token.startsWith("**")) parent.append(element("strong", "", token.slice(2, -2)));
      else {
        const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token);
        if (link && /^https?:\/\//i.test(link[2])) {
          const anchor = element("a", "", link[1]); anchor.href = link[2]; anchor.rel = "noopener noreferrer";
          parent.append(anchor);
        } else parent.append(document.createTextNode(link ? link[1] : token));
      }
      start = match.index + token.length;
    }
    parent.append(document.createTextNode(text.slice(start)));
  }
  function createCodeViewer(source, language = "text", filename = "Example output", options = {}) {
    const viewer = element("div", "code-viewer");
    const toolbar = element("div", "code-toolbar");
    const title = element("div", "code-title");
    title.append(element("strong", "", filename), element("span", "code-language", language === "python" ? "Python" : "Text"));
    const copy = element("button", "code-copy", "Copy code");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(source); showToast("Code copied."); }
      catch { showToast("Copy unavailable. Select the code and copy it manually."); }
    });
    toolbar.append(title, copy);
    const scroll = element("div", "code-scroll");
    scroll.tabIndex = 0;
    scroll.setAttribute("role", "region");
    scroll.setAttribute("aria-label", `${filename}, scrollable code`);
    const lines = source.split("\n").length - (source.endsWith("\n") ? 1 : 0);
    const startLine = options.startLine || 1;
    const focusIndex = options.focusTerm ? source.split("\n").findIndex((line) => line.includes(options.focusTerm)) : -1;
    const gutter = element("pre", "code-gutter");
    for (let index = 0; index < Math.max(lines, 1); index += 1) {
      if (index) gutter.append(document.createTextNode("\n"));
      gutter.append(element("span", index === focusIndex ? "code-focus-number" : "", String(startLine + index)));
    }
    gutter.setAttribute("aria-hidden", "true");
    const pre = element("pre", "code-content");
    if (focusIndex >= 0) {
      // Align the highlighted source line with the existing 1.65 line-height.
      const top = `calc(16px + ${focusIndex * 1.65}em)`;
      const bottom = `calc(16px + ${(focusIndex + 1) * 1.65}em)`;
      pre.style.backgroundImage = `linear-gradient(to bottom, transparent ${top}, #334537 ${top}, #334537 ${bottom}, transparent ${bottom})`;
      scroll.setAttribute("aria-label", `${filename}, scrollable code, focused line ${startLine + focusIndex}`);
    }
    const code = element("code");
    if (language === "python") {
      const pattern = /#[^\n]*|(?:[rRuUbBfF]{0,2})(?:"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|\b(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b|\b\d+(?:\.\d+)?\b/g;
      let offset = 0;
      for (const match of source.matchAll(pattern)) {
        code.append(document.createTextNode(source.slice(offset, match.index)));
        const token = match[0];
        const kind = token.startsWith("#") ? "comment" : /^(?:[rRuUbBfF]{0,2})['"]/.test(token) ? "string" : /^\d/.test(token) ? "number" : "keyword";
        code.append(element("span", `code-${kind}`, token));
        offset = match.index + token.length;
      }
      code.append(document.createTextNode(source.slice(offset)));
    } else code.textContent = source;
    pre.append(code); scroll.append(gutter, pre);
    const footer = element("div", "code-footer");
    const expand = element("button", "code-expand", "Expand code"); expand.type = "button";
    expand.setAttribute("aria-expanded", "false");
    expand.addEventListener("click", () => {
      const expanded = viewer.classList.toggle("is-expanded");
      expand.textContent = expanded ? "Collapse code" : "Expand code";
      expand.setAttribute("aria-expanded", String(expanded));
    });
    footer.append(element("span", "", "Read-only example"), expand);
    viewer.append(toolbar, scroll, footer);
    if (focusIndex >= 0) requestAnimationFrame(() => {
      if (viewer.isConnected) scroll.scrollTop = Math.max(0, focusIndex * parseFloat(getComputedStyle(pre).lineHeight) - 60);
    });
    return viewer;
  }
  function renderLesson(markdown) {
    const container = element("div", "pattern-lesson");
    let code = null;
    let codeLanguage = "text";
    let paragraph = [];
    let list = null;
    function flush() {
      if (paragraph.length) { const p = element("p"); appendInline(p, paragraph.join(" ")); container.append(p); paragraph = []; }
      if (list) { container.append(list); list = null; }
    }
    for (const line of markdown.split("\n")) {
      if (line.startsWith("```") || line.startsWith("~~~")) {
        flush();
        if (code !== null) { container.append(createCodeViewer(code, codeLanguage, codeLanguage === "python" ? "Python example" : "Example output")); code = null; }
        else { code = ""; codeLanguage = /^(?:```|~~~)(?:python|py)\s*$/i.test(line) ? "python" : "text"; }
      } else if (code) {
        code += `${line}\n`;
      } else if (code === "") {
        code += `${line}\n`;
      } else if (line.startsWith("# ")) {
        flush();
      } else if (line.startsWith("## ")) {
        flush(); const heading = element("h4"); appendInline(heading, line.slice(3)); container.append(heading);
      } else if (line.startsWith("### ")) {
        flush(); const heading = element("h5"); appendInline(heading, line.slice(4)); container.append(heading);
      } else if (/^\s*[-*] /.test(line)) {
        if (paragraph.length) flush();
        if (!list) list = element("ul");
        const item = element("li"); appendInline(item, line.trim().slice(2)); list.append(item);
      } else if (line.trim()) { if (list) flush(); paragraph.push(line.trim()); }
      else flush();
    }
    flush();
    if (code !== null) container.append(createCodeViewer(code, codeLanguage, "Example"));
    return container;
  }
  function showToast(message) {
    const toast = $("toast"); toast.textContent = message; toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 4200);
  }
  async function call(path, options = {}) {
    const headers = { "Content-Type": "application/json" };
    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    if (state.public && !state.token && path !== "/api/session") throw new Error("Session expired. Reload the page.");
    if (state.public && path === "/api/free-models") headers["X-Job-Id"] = newJobId();
    const response = await fetch(path, { ...options, headers: { ...headers, ...(options.headers || {}) } });
    const renewed = response.headers.get("X-Session-Token");
    if (state.public && response.ok && renewed && state.token) state.token = renewed;
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = typeof body.detail === "object" ? (body.detail.message || JSON.stringify(body.detail)) : body.detail;
      if (response.status === 401 && state.public) expireSession(false);
      else if (response.status === 401 && !$("auth-dialog").open) $("auth-dialog").showModal();
      throw new Error(message || `Request failed (${response.status})`);
    }
    return body;
  }
  function cancelJob(controller, job) {
    // Stop waiting immediately. The separate cancellation request may reach
    // a different serverless instance, so it is necessarily best-effort.
    controller?.abort();
    if (state.public && job) void call("/api/cancel", { method: "POST", headers: { "X-Job-Id": job }, body: "{}" }).catch(() => {});
  }
  function go(section) {
    if (section !== "cases") releaseCaseMedia();
    document.querySelectorAll(".view").forEach((el) => el.classList.toggle("active", el.id === section));
    document.querySelectorAll(".nav-item").forEach((el) => el.classList.toggle("active", el.dataset.section === section));
    $("breadcrumb").textContent = titles[section] || section;
    $("case-navigation").hidden = section !== "cases";
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  document.querySelectorAll("[data-section]").forEach((el) => el.addEventListener("click", () => go(el.dataset.section)));
  document.querySelectorAll("[data-go]").forEach((el) => el.addEventListener("click", () => go(el.dataset.go)));
  $("auth-button").addEventListener("click", () => $("auth-dialog").showModal());
  $("save-token").addEventListener("click", () => { state.token = $("auth-input").value; $("auth-input").value = ""; void initialize(); });

  // The supported top-level imports are defined by applied_ai.__all__.
  const sdkComponents = [
    ["AppliedAIClient", "Models", "Send requests through a configured model provider."],
    ["PromptTemplate", "Prompting", "Define and render a prompt with named variables."],
    ["TokenUsage", "Models", "Record input, output, and total token counts."],
    ["WorkflowStore", "Workflows", "Store workflow checkpoints using SQLite or PostgreSQL."],
    ["LLMProvider", "Models", "The provider interface used for model requests."],
    ["LLMRequest", "Models", "Describe a model request, messages, and generation options."],
    ["LLMResponse", "Models", "Inspect a provider response and its metadata."],
    ["Message", "Models", "Represent a message with a role and text content."],
    ["MockProvider", "Models", "Return controlled responses without a network connection."],
    ["ProviderCapabilities", "Models", "Describe the features available from a provider."],
    ["ProviderFactory", "Models", "Create a provider from environment configuration."],
    ["StructuredOutputSpec", "Models", "Describe the JSON schema expected from a model."],
    ["Document", "Knowledge", "Represent a document for retrieval."],
    ["LexicalRetriever", "Knowledge", "Retrieve documents using lexical matching."],
    ["GraphNode", "Workflows", "Define a named node in a state graph."],
    ["GraphSnapshot", "Workflows", "Represent the state of a workflow at a point in time."],
    ["StateGraph", "Workflows", "Connect and execute stateful workflow nodes."],
    ["WorkflowCheckpointError", "Workflows", "Report a corrupt or incompatible checkpoint."],
    ["WorkflowConflictError", "Workflows", "Report a workflow ownership or execution conflict."],
    ["LLMError", "Reliability", "Represent provider errors with diagnostic metadata."],
    ["ReliableProvider", "Reliability", "Wrap a provider with configured retry and failover behavior."],
    ["RetryPolicy", "Reliability", "Configure retry attempts, delays, and jitter."],
    ["RuntimeConfig", "Configuration", "Validate non-secret runtime configuration."],
    ["Settings", "Configuration", "Configure provider, model, and live-request settings."]
  ];
  // Package directories are listed separately from the supported top-level imports.
  const sdkModules = [
    ["core", "Provider-neutral requests, responses, messages, and errors."],
    ["evaluation", "Offline response evaluation, cost, and readiness helpers."],
    ["execution", "Isolated execution boundaries and sandbox adapters."],
    ["inference", "Concurrent execution for synchronous providers."],
    ["integrations", "Optional integration boundaries for application services."],
    ["knowledge", "Lexical retrieval and source-aware prompt composition."],
    ["media", "Media provider interfaces and local audio helpers."],
    ["memory", "Bounded conversation memory."],
    ["observability", "In-process request event collection."],
    ["optimization", "Response caching and optimization helpers."],
    ["orchestration", "Workflow graphs, state, and persistence."],
    ["prompting", "Prompt templates and composition utilities."],
    ["providers", "Model provider adapters and factory."],
    ["reasoning", "Bounded reasoning and verification utilities."],
    ["reliability", "Opt-in reliability policies and utilities."],
    ["routing", "Selection of providers and model IDs."],
    ["security", "Input and secret-safety helpers."]
  ];
  const sdkSnippets = {
    TokenUsage: 'from applied_ai import TokenUsage\n\nusage = TokenUsage(input_tokens=3, output_tokens=2, total_tokens=5)',
    PromptTemplate: 'from applied_ai import PromptTemplate\n\nprompt = PromptTemplate("Explain {topic}").render({"topic": "retrieval"})',
    AppliedAIClient: 'from applied_ai import AppliedAIClient, MockProvider\n\nclient = AppliedAIClient(MockProvider(), model="mock-model")\nprint(client.ask("Hello").text)',
    WorkflowStore: 'from applied_ai import WorkflowStore\n\nstore = WorkflowStore.sqlite("workflows.sqlite")'
  };
  let sdkTab = "modules", sdkModuleSelected = "core", sdkModuleQuery = "", sdkFileSelected = "", sdkSelected = "TokenUsage", sdkQuery = "", sdkCategory = "";
  function openPattern(pattern) {
    $("pattern-filter").value = pattern.category;
    $("pattern-search").value = "";
    selectedPrompt = pattern.id; promptTab = "overview";
    renderPatterns(); go("patterns");
  }
  function sdkExampleButton(pattern) {
    const button = element("button", "sdk-example-link", `${pattern.name} →`);
    button.type = "button"; button.addEventListener("click", () => openPattern(pattern));
    return button;
  }
  function renderSdk() {
    const content = $("sdk-content"); clear(content);
    document.querySelectorAll("[data-sdk-tab]").forEach((tab) => tab.setAttribute("aria-selected", String(tab.dataset.sdkTab === sdkTab)));
    if (sdkTab === "getting-started") {
      const wrap = element("div", "sdk-getting-started");
      const hero = element("div", "sdk-download-card panel");
      const emblem = element("div", "sdk-download-icon", "⇩"); emblem.setAttribute("aria-hidden", "true");
      const introduction = element("div", "sdk-download-intro");
      introduction.append(element("h2", "", "Download the Python SDK"), element("p", "", "Get the SDK source and installation files as a ZIP archive."));
      const downloadRow = element("div", "sdk-download-actions");
      const download = element("button", "primary-button", "↓  Download SDK ZIP"); download.type = "button";
      download.addEventListener("click", async () => {
        download.disabled = true; download.textContent = "Preparing download…";
        try {
          if (state.public && !state.token) throw new Error("Session expired. Reload the page to start a new session.");
          const headers = state.token ? { Authorization: `Bearer ${state.token}` } : {};
          const response = await fetch("/api/sdk/download", { headers });
          if (!response.ok) {
            const body = await response.json().catch(() => ({}));
            if (response.status === 401 && state.public) expireSession(false);
            throw new Error(typeof body.detail === "string" ? body.detail : "Unable to download the SDK.");
          }
          const url = URL.createObjectURL(await response.blob());
          const link = document.createElement("a"); link.href = url; link.download = "applied-ai-sdk.zip"; link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (err) { showToast(err.message); }
        finally { download.disabled = false; download.textContent = "↓  Download SDK ZIP"; }
      });
      downloadRow.append(download, element("span", "sdk-download-badge", "Python 3.12+ · Source package")); introduction.append(downloadRow); hero.append(emblem, introduction); wrap.append(hero);
      const install = element("div", "sdk-install panel"); install.append(element("h2", "", "Install the SDK"));
      const steps = element("div", "sdk-steps");
      [["1", "Download and unzip", "Extract the ZIP archive to a folder on your computer."], ["2", "Open a terminal", "Open a terminal in the extracted applied-ai-sdk folder."], ["3", "Install locally", "Install the package and its required dependencies:"]].forEach(([number, title, description], index) => {
        const step = element("div", "sdk-step"); step.append(element("span", "sdk-step-number", number));
        const info = element("div"); info.append(element("strong", "", title), element("p", "", description));
        if (index === 2) info.append(createCodeViewer("python -m pip install .", "text", "Terminal"));
        step.append(info); steps.append(step);
      });
      install.append(steps); wrap.append(install);
      const included = element("div", "sdk-included panel"); included.append(element("strong", "", "What’s included"), element("span", "", "SDK source · Package configuration · README · License · Installation guide")); wrap.append(included);
      const first = element("div", "sdk-info panel"); first.append(element("h2", "", "Make your first offline request"), element("p", "helper", "The SDK is pre-1.0. This offline example does not require an API key."), createCodeViewer(sdkSnippets.AppliedAIClient, "python", "hello.py")); wrap.append(first);
      content.append(wrap); return;
    }
    if (sdkTab === "modules") {
      const toolbar = element("div", "sdk-toolbar");
      const search = element("input"); search.type = "search"; search.placeholder = "Search SDK modules or files"; search.value = sdkModuleQuery; search.setAttribute("aria-label", "Search SDK modules");
      search.addEventListener("input", () => { sdkModuleQuery = search.value; renderSdk(); const next = $("sdk-content").querySelector('input[type="search"]'); next.focus(); next.setSelectionRange(sdkModuleQuery.length, sdkModuleQuery.length); });
      toolbar.append(search); content.append(toolbar);
      content.append(element("p", "helper sdk-module-notice", "Browse the actual SDK source. The supported pre-1.0 API is listed under Top-level imports; other module APIs may change."));
      const layout = element("div", "sdk-explorer"), list = element("section", "sdk-list panel"), filesPanel = element("section", "sdk-files panel"), detail = element("section", "sdk-detail panel");
      list.setAttribute("aria-label", "SDK modules"); filesPanel.setAttribute("aria-label", "Python files"); detail.setAttribute("aria-label", "Source code details");
      list.append(element("h2", "sdk-column-title", "Modules"));
      const descriptions = new Map(sdkModules);
      const all = state.catalog?.sdk_modules || [];
      const query = sdkModuleQuery.trim().toLowerCase();
      const items = all.filter((module) => `${module.name} ${descriptions.get(module.name) || ""} ${module.files.map((file) => file.path).join(" ")}`.toLowerCase().includes(query));
      if (state.catalog && !items.some((module) => module.name === sdkModuleSelected)) { sdkModuleSelected = items[0]?.name || ""; sdkFileSelected = ""; }
      items.forEach((module) => {
        const name = module.name, description = descriptions.get(name) || (name === "(root)" ? "Core package entry points and configuration." : "Python SDK module.");
        const row = element("button", "sdk-component"); row.type = "button"; row.setAttribute("aria-pressed", String(name === sdkModuleSelected));
        const text = element("span", "sdk-component-text"); text.append(element("strong", "", name === "(root)" ? "applied_ai (root)" : name), element("span", "", description));
        row.append(element("span", "sdk-component-icon", "◇"), text);
        row.addEventListener("click", () => { sdkModuleSelected = name; sdkFileSelected = ""; renderSdk(); [...$("sdk-content").querySelectorAll(".sdk-component")].find((item) => item.dataset.module === name)?.focus(); });
        row.dataset.module = name; list.append(row);
      });
      const module = items.find((item) => item.name === sdkModuleSelected);
      if (!module) {
        filesPanel.append(element("p", "helper", state.catalog ? "No matching SDK modules or files." : "Loading SDK source…"));
        detail.append(element("p", "helper", state.catalog ? "Try another search." : "Connect to the backend to browse source files."));
      } else {
        filesPanel.append(element("h2", "sdk-column-title", `${module.name === "(root)" ? "applied_ai" : module.name} / files`));
        const matchingFiles = module.files.filter((file) => !query || module.name.toLowerCase().includes(query) || (descriptions.get(module.name) || "").toLowerCase().includes(query) || file.path.toLowerCase().includes(query));
        if (!matchingFiles.some((file) => file.path === sdkFileSelected)) sdkFileSelected = matchingFiles[0]?.path || "";
        matchingFiles.forEach((file) => {
          const label = module.name === "(root)" ? file.path : file.path.slice(module.name.length + 1);
          const button = element("button", "sdk-file", `▤  ${label}`); button.type = "button"; button.dataset.file = file.path;
          button.setAttribute("aria-pressed", String(file.path === sdkFileSelected));
          button.addEventListener("click", () => { sdkFileSelected = file.path; renderSdk(); [...$("sdk-content").querySelectorAll(".sdk-file")].find((item) => item.dataset.file === file.path)?.focus(); });
          filesPanel.append(button);
        });
        const file = matchingFiles.find((item) => item.path === sdkFileSelected);
        if (file) {
          detail.append(element("div", "tiny-label", "SDK SOURCE FILE"), element("h2", "", file.path.split("/").pop()), element("p", "sdk-file-path", `src/applied_ai/${file.path}`));
          detail.append(element("h3", "", "In this file"));
          const members = element("div", "sdk-members");
          file.members.forEach((member) => {
            const item = element("div", "sdk-member");
            item.append(element("strong", "", member.name), element("span", "", `${member.kind}${member.description ? ` · ${member.description}` : ""}`)); members.append(item);
          });
          if (!file.members.length) members.append(element("p", "helper", "No public classes or functions are defined directly in this file. It may re-export definitions from other files."));
          detail.append(members, element("h3", "", "Source code"), createCodeViewer(file.source, "python", file.path.split("/").pop()));
          const matches = (state.catalog?.patterns || []).filter((pattern) => module.name !== "(root)" && (pattern.source_code || "").includes(`applied_ai.${module.name}`));
          detail.append(element("h3", "", "Related handbook examples")); const used = element("div", "sdk-example-list");
          matches.slice(0, 8).forEach((pattern) => used.append(sdkExampleButton(pattern)));
          if (!matches.length) used.append(element("p", "helper", "No direct handbook example found.")); detail.append(used);
        }
      }
      layout.append(list, filesPanel, detail); content.append(layout); return;
    }
    const toolbar = element("div", "sdk-toolbar");
    const search = element("input", "", undefined); search.type = "search"; search.placeholder = "Search components"; search.value = sdkQuery; search.setAttribute("aria-label", "Search SDK components");
    search.addEventListener("input", () => { sdkQuery = search.value; renderSdk(); const next = $("sdk-content").querySelector('input[type="search"]'); next.focus(); next.setSelectionRange(sdkQuery.length, sdkQuery.length); });
    const filter = element("select"); filter.setAttribute("aria-label", "Filter SDK capability"); filter.append(new Option("All capabilities", ""));
    [...new Set(sdkComponents.map((item) => item[1]))].forEach((category) => filter.append(new Option(category, category)));
    filter.value = sdkCategory; filter.addEventListener("change", () => { sdkCategory = filter.value; renderSdk(); });
    toolbar.append(search, filter); content.append(toolbar);
    const layout = element("div", "sdk-layout"), list = element("div", "sdk-list panel"), detail = element("div", "sdk-detail panel");
    const items = sdkComponents.filter(([name, category, description]) => (!sdkCategory || category === sdkCategory) && `${name} ${category} ${description}`.toLowerCase().includes(sdkQuery.toLowerCase()));
    if (!items.some(([name]) => name === sdkSelected)) sdkSelected = items[0]?.[0] || "";
    items.forEach(([name, category, description]) => {
      const row = element("button", "sdk-component"); row.type = "button"; row.setAttribute("aria-pressed", String(name === sdkSelected));
      const text = element("span", "sdk-component-text"); text.append(element("strong", "", name), element("span", "", description));
      row.append(element("span", "sdk-component-icon", "◇"), text, element("span", "sdk-component-tag", category));
      row.addEventListener("click", () => { sdkSelected = name; renderSdk(); [...$("sdk-content").querySelectorAll(".sdk-component")].find((item) => item.querySelector("strong").textContent === name)?.focus(); }); list.append(row);
    });
    if (!items.length) { list.append(element("p", "helper", "No components match your search.")); detail.append(element("p", "helper", "Try another search or capability.")); }
    else {
      const [name, category, description] = items.find(([item]) => item === sdkSelected);
      detail.append(element("div", "tiny-label", category.toUpperCase()), element("h2", "", name), element("p", "sdk-detail-description", description), element("h3", "", "Import"));
      detail.append(createCodeViewer(sdkSnippets[name] || `from applied_ai import ${name}`, "python", "Python"));
      const matches = (state.catalog?.patterns || []).filter((p) => new RegExp(`\\b${name}\\b`).test(p.source_code || ""));
      detail.append(element("h3", "", "Used in")); const used = element("div", "sdk-example-list");
      matches.slice(0, 6).forEach((pattern) => used.append(sdkExampleButton(pattern)));
      if (!matches.length) used.append(element("p", "helper", "No direct handbook example found."));
      detail.append(used);
      const start = element("button", "text-link sdk-start-link", "View installation steps →"); start.type = "button"; start.addEventListener("click", () => { sdkTab = "getting-started"; renderSdk(); }); detail.append(start);
    }
    layout.append(list, detail); content.append(layout);
  }
  document.querySelectorAll("[data-sdk-tab]").forEach((tab) => tab.addEventListener("click", () => { sdkTab = tab.dataset.sdkTab; renderSdk(); }));
  renderSdk();

  function promptSummary(lesson) {
    const paragraphs = lesson.split(/\n\s*\n/).map((part) => part.replace(/^#{1,6} [^\n]*\n/gm, "").trim()).filter(Boolean);
    return (paragraphs.find((part) => !part.startsWith("#") && !part.startsWith("```")) || "Explore this engineering pattern.")
      .replaceAll("**", "").replaceAll("`", "").replace(/\s+/g, " ").trim();
  }

  function renderPromptLibrary(patterns, grid) {
    grid.classList.add("prompt-library");
    if (!patterns.length) {
      selectedPrompt = null;
      grid.append(element("div", "empty-card", "No matching patterns. Try another search."));
      return;
    }
    if (!patterns.some((p) => p.id === selectedPrompt)) {
      selectedPrompt = patterns[0].id;
      promptTab = "overview";
    }
    const current = patterns.find((p) => p.id === selectedPrompt);
    const path = element("div", "prompt-path");
    const header = element("div", "prompt-path-header");
    header.append(element("h2", "", "Suggested learning path"), element("span", "", `${patterns.length} patterns`));
    path.append(header);
    const categoryPatterns = state.catalog.patterns.filter((p) => p.category === patterns[0].category);
    patterns.forEach((pattern) => {
      const row = element("button", "prompt-row");
      row.type = "button";
      row.dataset.patternId = pattern.id;
      row.setAttribute("aria-pressed", String(pattern.id === selectedPrompt));
      const number = categoryPatterns.findIndex((p) => p.id === pattern.id) + 1;
      row.append(element("span", "prompt-number", String(number).padStart(2, "0")));
      const content = element("span", "prompt-row-content");
      content.append(element("strong", "", pattern.name), element("span", "", promptSummary(pattern.overview || "")));
      row.append(content, element("span", "prompt-arrow", "›"));
      row.addEventListener("click", () => {
        selectedPrompt = pattern.id; promptTab = "overview"; renderPatterns();
        [...grid.querySelectorAll(".prompt-row")].find((item) => item.dataset.patternId === pattern.id)?.focus();
      });
      path.append(row);
    });
    const detail = element("section", "prompt-detail");
    detail.setAttribute("aria-label", `${current.name} details`);
    detail.append(element("h2", "", current.name));
    const tabs = element("div", "prompt-tabs");
    for (const [id, label] of [["overview", "Overview"], ["code", "Code"], ["experiment", "Experiment"]]) {
      const button = element("button", "prompt-tab", label);
      button.type = "button";
      button.dataset.tab = id;
      button.setAttribute("aria-pressed", String(promptTab === id));
      button.addEventListener("click", () => {
        promptTab = id; renderPatterns();
        [...grid.querySelectorAll(".prompt-tab")].find((item) => item.dataset.tab === id)?.focus();
      });
      tabs.append(button);
    }
    detail.append(tabs);
    const body = element("div", "prompt-detail-body");
    if (promptTab === "overview") body.append(renderLesson(current.overview || "Lesson unavailable."));
    if (promptTab === "code") {
      if (current.source_code) body.append(createCodeViewer(current.source_code, "python", "run.py"));
      else body.append(element("p", "helper", "Code unavailable."));
    }
    if (promptTab === "experiment") {
      if (current.playground_example) {
        body.append(element("p", "", "Try the available playground exercise for this pattern."));
        const run = element("button", "primary-button", "Open playground →");
        run.addEventListener("click", () => { $("example-select").value = current.playground_example; updateExample(); go("playground"); });
        body.append(run);
      } else body.append(element("p", "helper", "An interactive playground exercise is not available for this pattern yet. You can read the lesson and run its example locally."));
    }
    detail.append(body);
    grid.append(path, detail);
  }

  function renderPatterns() {
    const filter = $("pattern-filter").value;
    const query = $("pattern-search").value.toLowerCase();
    const grid = $("pattern-grid"); clear(grid);
    grid.classList.remove("prompt-library");
    const patterns = (state.catalog?.patterns || []).filter((p) => (!filter || filter === p.category) &&
      `${p.name} ${p.category} ${p.id}`.toLowerCase().includes(query));
    if (filter) { renderPromptLibrary(patterns, grid); return; }
    patterns.forEach((p) => {
      const card = element("article", "pattern-card");
      card.append(element("div", "card-id", p.category.replaceAll("_", " ")));
      card.append(element("h3", "", p.name));
      if (p.lesson) {
        const description = p.lesson.split("\n").find((line) => line.trim() && !line.startsWith("#") && !line.startsWith("```"));
        if (description) card.append(element("p", "pattern-summary", description.replaceAll("**", "")));
      }
      if (p.lesson && p.source_code) {
        const patternId = p.id.split(".").pop();
        const details = element("details", "pattern-details");
        details.append(element("summary", "text-link", "Read lesson and view code"));
        details.append(renderLesson(p.overview || "Lesson unavailable."));
        details.append(createCodeViewer(p.source_code, "python", "run.py"));
        card.append(details);

      }
      const bottom = element("div", "card-bottom");
      bottom.append(element("span", "chip", p.offline ? "OFFLINE READY" : "OPTIONAL LIVE"));
      if (p.playground_example) {
        const button = element("button", "text-link", "Explore ↗");
        button.addEventListener("click", () => { $("example-select").value = p.playground_example; updateExample(); go("playground"); });
        bottom.append(button);
      }
      card.append(bottom); grid.append(card);
    });
    if (!grid.children.length) grid.append(element("div", "empty-card", "No matching patterns"));
  }
  $("pattern-filter").addEventListener("change", renderPatterns);
  $("pattern-search").addEventListener("input", renderPatterns);

  function updateExample() {
    const spec = state.catalog?.examples.find((e) => e.id === $("example-select").value);
    if (!spec) return;
    clearResult();
    $("example-input-label").textContent = spec.parameter_name.toUpperCase();
    $("example-input").value = spec.default;
    $("example-input").placeholder = spec.placeholder;
    $("example-description").textContent = spec.summary;
    $("char-count").textContent = spec.default.length;
    $("live-toggle").checked = false;
    $("live-toggle").disabled = !state.config?.live_enabled || !spec.live_supported;
  }
  $("example-select").addEventListener("change", updateExample);
  $("example-input").addEventListener("input", () => { clearResult(); $("char-count").textContent = $("example-input").value.length; });
  $("model-select").addEventListener("change", clearResult);
  $("refresh-models").addEventListener("click", async () => {
    try {
      const catalog = await call("/api/free-models");
      const select = $("model-select"); clear(select);
      select.append(new Option("Automatic free model", "openrouter/free"));
      catalog.models.forEach((model) => select.append(new Option(model.name, model.id)));
      showToast(`${catalog.models.length} free models found.`);
    } catch (err) { showToast(err.message); }
  });
  function renderResult(result) {
    $("output-empty").hidden = true; $("output-content").hidden = false;
    $("result-provider").textContent = `${result.provider} / ${result.model}`;
    $("result-attempts").textContent = format(result.attempts);
    $("result-latency").textContent = `${result.latency_ms} ms`;
    $("result-cost").textContent = result.cost_usd == null ? "N/A" : `$${result.cost_usd}`;
    const responseText = $("result-text");
    const responseToggle = $("response-toggle");
    responseText.classList.remove("expanded");
    responseText.textContent = result.output;
    responseToggle.hidden = false;
    requestAnimationFrame(() => {
      const overflowing = responseText.scrollHeight > responseText.clientHeight + 1;
      responseToggle.hidden = !overflowing;
      responseToggle.textContent = "Expand response";
      responseToggle.setAttribute("aria-expanded", "false");
    });
    $("result-validation").textContent = JSON.stringify(result.validation, null, 2);
    $("result-usage").textContent = result.usage == null ? "Provider usage unavailable" : JSON.stringify(result.usage, null, 2);
    $("result-notes").textContent = `${result.notes} · ${result.cost_note}`;
    clear($("result-trace"));
    result.trace.forEach((step, idx) => $("result-trace").append(element("div", "trace-item", `${idx + 1}. ${step.step} — ${step.status}${step.attempt ? ` (attempt ${step.attempt})` : ""}`)));
    $("run-state").textContent = "COMPLETED";
  }
  $("response-toggle").addEventListener("click", () => {
    const responseText = $("result-text");
    const expanded = responseText.classList.toggle("expanded");
    const toggle = $("response-toggle");
    toggle.textContent = expanded ? "Collapse response" : "Expand response";
    toggle.setAttribute("aria-expanded", String(expanded));
  });
  $("download-result").addEventListener("click", () => {
    const blob = new Blob([$("result-text").textContent], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "playground-response.txt"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  $("run-button").addEventListener("click", async () => {
    const btn = $("run-button"); btn.disabled = true; btn.textContent = "Running…";
    clearResult();
    const version = resultVersion;
    runController = new AbortController();
    const job = state.public ? newJobId() : "";
    state.currentJob = job;
    $("cancel-run").hidden = !state.public;
    $("run-state").textContent = "RUNNING";
    try {
      const live = $("live-toggle").checked;
      const key = $("openrouter-key").value;
      if (live && !key.trim()) throw new Error("Enter your OpenRouter key for live requests.");
      const response = await call("/api/run", { method: "POST", signal: runController.signal,
        headers: { ...(live ? { "X-OpenRouter-Key": key } : {}), ...(job ? { "X-Job-Id": job } : {}) },
        body: JSON.stringify({ example_id: $("example-select").value, value: $("example-input").value, live, model: $("model-select").value }) });
      if (version === resultVersion) { renderResult(response.result); $("quota-left").textContent = response.quota.remaining; }
    } catch (err) { if (version === resultVersion) { $("run-state").textContent = "ERROR"; showToast(err.message); } }
    finally { runController = null; state.currentJob = ""; $("cancel-run").hidden = true; btn.disabled = false; btn.textContent = "▶   Run example    ↗"; }
  });
  $("cancel-run").addEventListener("click", () => {
    cancelJob(runController, state.currentJob);
    clearResult();
  });
  const caseStudies = [
    { directory: "autonomous_debate", label: "Autonomous Debate", example: "case_debate", intro: "Explore a saved debate, or guide a source-based discussion on your own motion.", preview: "Should open-source disk polishing become a standard method for preserving optical media?", flow: ["Choose a motion and source", "Hear opposing speakers", "Review the moderator’s summary"] },
    { directory: "citizen_assist", label: "Civic Chatbot", example: "case_citizen_assist", intro: "A civic assistant that answers questions, helps prepare reports, and chats with residents.", preview: "Explore information, reporting, and general chat.", flow: ["Understand the message", "Choose a path", "Respond with context"] },
    { directory: "loop_tool_agent", label: "Loop Tool Agent", example: "case_loop_agent", intro: "Follow one math question through a model, a calculator, and a final answer.", preview: "Review the model’s tool actions and the result for one question.", flow: ["Choose a math question", "Request a calculation", "Review the answer"] },
    { directory: "prompt_forge", label: "PromptForge", example: "case_prompt_forge", intro: "Turn a rough software request into a structured, reviewable prompt.", preview: "A portfolio request is reviewed for missing details and rewritten as an implementation prompt.", flow: ["Enter a request", "Review missing details", "Refine the prompt"] },
    { directory: "whybuddy", label: "WhyBuddy", example: "case_whybuddy", intro: "Explore a saved illustrated lesson or create a script and image prompts for a new question.", preview: "Bees collect nectar and turn it into honey to store food for the colony.", flow: ["Ask a question", "Write a lesson script", "Plan illustrations"] },
  ];
  let caseSources = null;
  let caseRuntimeSources = null;
  async function loadCaseSources() {
    if (!caseSources || !caseRuntimeSources) {
      const result = await call("/api/case-studies/sources");
      caseSources = result.case_studies;
      caseRuntimeSources = result.runtime;
    }
  }
  let caseMediaUrls = [];
  let caseViewVersion = 0;
  function releaseCaseMedia() {
    caseViewVersion += 1;
    caseMediaUrls.forEach((url) => URL.revokeObjectURL(url));
    caseMediaUrls = [];
  }
  const caseRuns = {};
  const caseSteps = {
    autonomous_debate: ["Moderator", "Speaker for", "Speaker against", "Moderator summary"],
    citizen_assist: ["Identify the issue", "Check for missing details", "Suggest a route"],
    prompt_forge: ["Clarify requirements", "Draft prompt", "Review prompt"],
    prompt_forge_single: ["Review prompt"],
    whybuddy: ["Outline lesson", "Write slide scripts", "Suggest image prompts"],
  };
  const caseCodeGuide = {
    autonomous_debate: [["debate_workflow.py", "_load_research", "Read the research input."], ["debate_workflow.py", "_live_prompt", "Build a source-based prompt for each speaker."], ["debate_workflow.py", "generate_live_debate", "Generate the ordered debate turns."], ["debate_workflow.py", "synthesize_episode_audio", "Turn the transcript into spoken audio."], ["debate_workflow.py", "main", "Run the complete workflow with OpenRouter and TTS.ai."]],
    citizen_assist: [["chat_workflow.py", "load_reference_data", "Load the information base and demo agency routes."], ["chat_workflow.py", "interpret_message", "Classify the conversation and extract report details."], ["chat_workflow.py", "respond", "Select the appropriate path and prepare a reply."]],
    loop_tool_agent: [["one_question.py", "calculate", "Evaluate a bounded arithmetic expression."], ["one_question.py", "run_question", "Run one model and calculator loop and collect its event log."], ["one_question.py", "main", "Select one dataset question and run it with OpenRouter."]],
    prompt_forge: [["prompt_workflow.py", "review_prompt", "Send one request and validate the structured review."], ["prompt_workflow.py", "main", "Run the reviewer with an OpenRouter key."]],
    whybuddy: [["lesson_workflow.py", "create_lesson", "Generate a validated lesson and visual prompts."], ["lesson_workflow.py", "main", "Run the lesson workflow with OpenRouter."]],
  };
  async function showCaseGuide(study, target, execution = null, stepName = "") {
    clear(target);
    await loadCaseSources();
    if (execution) {
      const referenceSymbol = execution.startsWith("ref:") ? execution.slice(4) : "";
      const referenceFile = referenceSymbol && (caseSources[study.directory] || []).find((file) => file.name === "run.py");
      if (referenceFile) {
        const lines = referenceFile.source.split("\n");
        const start = lines.findIndex((line) => line.startsWith(`def ${referenceSymbol}(`));
        if (start >= 0) {
          let end = start + 1;
          while (end < lines.length && (!lines[end] || /^\s/.test(lines[end]) || lines[end].startsWith(")"))) end += 1;
          target.append(element("h4", "", `Code used by this simulation · run.py:${start + 1}`));
          const focusTerm = study.directory === "whybuddy" ? (stepName === "Write slide scripts" ? "script=" : stepName === "Suggest image prompts" ? "image" : "question") : "provider.generate";
          target.append(createCodeViewer(lines.slice(start, end).join("\n"), "python", `run.py · ${referenceSymbol}`, { startLine: start + 1, focusTerm }));
        }
      }
      const runtime = referenceSymbol ? null : caseRuntimeSources[execution === "calculator" ? "calculator" : execution === "prompt_agents" ? "prompt_agents" : execution === "prompt_review" ? "prompt_review" : execution === "debate" ? "debate" : execution === "math_agent" ? "math_agent" : execution === "civic_offline" ? "civic_offline" : "workflow"];
      if (runtime) {
        target.append(element("h4", "", `Code used by this simulation · ${runtime.filename}:${runtime.line}`));
        const focusTerm = execution === "prompt_agents" || execution === "prompt_review" || execution === "debate" ? `"${stepName}"` : execution === "civic_offline" ? "ready =" : "";
        target.append(createCodeViewer(runtime.source, "python", runtime.filename, { startLine: runtime.line, focusTerm }));
      }
      target.append(element("h4", "", "Related case-study reference"));
    }
    for (const [filename, symbol, description] of caseCodeGuide[study.directory] || []) {
      const file = (caseSources[study.directory] || []).find((entry) => entry.name === filename);
      if (!file) continue;
      const section = element("details", "pattern-details");
      section.append(element("summary", "", `${symbol || filename} — ${description}`));
      const lines = file.source.split("\n");
      const start = symbol ? lines.findIndex((line) => line.startsWith(`def ${symbol}(`) || line.startsWith(`async def ${symbol}(`)) : -1;
      if (start >= 0) {
        let end = start + 1;
        while (end < lines.length && (!lines[end] || /^\s/.test(lines[end]) || lines[end].startsWith(")"))) end += 1;
        section.append(element("p", "", `Relevant function, starting at line ${start + 1}`));
        section.append(createCodeViewer(lines.slice(start, end).join("\n"), "python", `${filename} · ${symbol}`, { startLine: start + 1 }));
      }
      const full = element("details", "pattern-details");
      full.append(element("summary", "", "View full file"), createCodeViewer(file.source, "python", filename));
      section.append(full);
      target.append(section);
    }
  }
  function renderCases() {
    releaseCaseMedia();
    const content = $("case-content"); clear(content);
    const grid = element("div", "pattern-grid");
    for (const study of caseStudies) {
      const spec = state.catalog.examples.find((example) => example.id === study.example);
      if (!spec) continue;
      const card = element("div", "panel");
      card.append(element("h2", "", study.label), element("p", "", study.intro));
      const preview = element("div", "case-preview");
      preview.append(element("span", "tiny-label", "EXAMPLE RESULT"), element("p", "", study.preview));
      card.append(preview);
      const open = element("button", "secondary-button", "Open case →");
      open.type = "button";
      open.addEventListener("click", () => { void openCase(study, spec); });
      card.append(open); grid.append(card);
    }
    content.append(grid);
  }
  function populateCaseNavigation() {
    const navigation = $("case-navigation"); clear(navigation);
    const allCases = element("button", "case-nav-item", "All cases");
    allCases.type = "button"; allCases.addEventListener("click", renderCases);
    navigation.append(allCases);
    for (const study of caseStudies) {
      const button = element("button", "case-nav-item", study.label); button.type = "button";
      button.addEventListener("click", () => {
        const spec = state.catalog.examples.find((example) => example.id === study.example);
        if (spec) void openCase(study, spec);
      });
      navigation.append(button);
    }
  }
  async function openCase(study, spec) {
    const content = $("case-content"); clear(content);
    const back = element("button", "secondary-button", "← All cases");
    back.type = "button"; back.addEventListener("click", renderCases);
    const panel = element("div", "panel");
    panel.append(element("h2", "", study.label), element("p", "", study.intro));
    if (study.directory === "citizen_assist") panel.append(element("p", "", "Project: CitizenAssist"));
    const tabs = element("div", "sdk-tabs case-tabs");
    tabs.setAttribute("role", "tablist"); tabs.setAttribute("aria-label", `${study.label} sections`);
    const body = element("div"); body.id = "case-tab-panel"; body.setAttribute("role", "tabpanel");
    const availableTabs = ["Overview", "Code", "Sample result", "Try it"];
    const buttons = [];
    function selectTab(tab, focus = false) {
      buttons.forEach((button) => {
        const selected = button.textContent === tab;
        button.setAttribute("aria-selected", String(selected)); button.tabIndex = selected ? 0 : -1;
        if (selected) { body.setAttribute("aria-labelledby", button.id); if (focus) button.focus(); }
      });
      void showCaseTab(study, spec, tab, body, selectTab);
    }
    availableTabs.forEach((tab, index) => {
      const button = element("button", "sdk-tab", tab); button.type = "button";
      button.id = `case-tab-${index}`; button.setAttribute("role", "tab"); button.setAttribute("aria-controls", body.id);
      button.addEventListener("click", () => selectTab(tab));
      button.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        const target = event.key === "Home" ? 0 : event.key === "End" ? availableTabs.length - 1 : (index + (event.key === "ArrowRight" ? 1 : -1) + availableTabs.length) % availableTabs.length;
        selectTab(availableTabs[target], true);
      });
      buttons.push(button); tabs.append(button);
    });
    panel.append(tabs, body); content.append(back, panel); selectTab("Overview");
  }
  async function showCaseTab(study, spec, tab, body, selectTab) {
    releaseCaseMedia();
    const viewVersion = caseViewVersion;
    clear(body);
    if (study.directory === "whybuddy" && tab === "Sample result") {
      const status = element("p", "helper", "Loading the saved lesson…"); body.append(status);
      try {
        const sample = await call("/api/case-studies/whybuddy-sample");
        if (viewVersion !== caseViewVersion) return;
        clear(body);
        const intro = element("section", "buddy-intro");
        intro.append(element("span", "tiny-label", "SAVED LESSON"), element("h3", "", sample.question), element("p", "helper", "A captured WhyBuddy lesson with narration and seven illustrated scenes."));
        const video = element("video", "buddy-video"); video.controls = true; video.preload = "metadata"; video.setAttribute("aria-label", "Saved WhyBuddy lesson video");
        const mediaStatus = element("p", "helper", "Loading saved video…");
        const transcript = element("section", "buddy-narration"); transcript.append(element("h3", "", "Narration"), element("p", "", sample.script));
        const scenes = element("div", "buddy-scenes");
        const images = sample.imagePrompts.map((prompt, index) => {
          const card = element("article", "buddy-scene");
          const image = element("img"); image.alt = `Saved illustration for scene ${index + 1}`; image.loading = "lazy";
          card.append(image, element("span", "tiny-label", `SCENE ${String(index + 1).padStart(2, "0")}`), element("p", "", prompt)); scenes.append(card); return image;
        });
        body.append(intro, video, mediaStatus, transcript, element("h3", "", "Illustrated scenes"), scenes);
        const headers = state.token ? { Authorization: `Bearer ${state.token}` } : {};
        const loadMedia = async (id, target) => {
          const response = await fetch(`/api/case-studies/media/${id}`, { headers });
          if (!response.ok) throw new Error("Saved media is unavailable.");
          const blob = await response.blob(); if (viewVersion !== caseViewVersion) return;
          const url = URL.createObjectURL(blob); caseMediaUrls.push(url); target.src = url;
        };
        const results = await Promise.allSettled([loadMedia("whybuddy-video", video), ...images.map((image, index) => loadMedia(`whybuddy-slide-${index}`, image))]);
        if (viewVersion !== caseViewVersion) return;
        if (results.some((result) => result.status === "rejected")) mediaStatus.textContent = "Some saved media could not be loaded."; else mediaStatus.remove();
      } catch (error) { if (viewVersion === caseViewVersion) status.textContent = `Could not load the saved lesson: ${error.message}`; }
      return;
    }
    if (study.directory === "whybuddy" && tab === "Try it") {
      const saved = caseRuns.whybuddy ||= { input: "", outputs: [], live: false };
      const form = element("form", "buddy-form");
      const questionLabel = element("label", "field-label", "LEARNER’S QUESTION");
      const question = element("textarea"); question.rows = 4; question.required = true; question.maxLength = 500;
      question.placeholder = "e.g. Why do leaves change color?"; question.value = saved.buddyDraft || ""; questionLabel.append(question);
      question.addEventListener("input", () => { saved.buddyDraft = question.value; });
      const example = element("button", "secondary-button", "Fill in an example"); example.type = "button";
      example.addEventListener("click", () => { question.value = "Why do bees make honey?"; saved.buddyDraft = question.value; });
      const keyLabel = element("label", "field-label", "OPENROUTER API KEY");
      const key = element("input", "case-api-key"); key.type = "password"; key.required = true; key.maxLength = 512; key.autocomplete = "off"; key.placeholder = "Enter your OpenRouter API key"; keyLabel.append(key);
      const run = element("button", "primary-button", "Create lesson →"); run.type = "submit"; run.disabled = !state.config?.live_enabled;
      const cancel = element("button", "secondary-button", "Cancel run"); cancel.type = "button"; cancel.hidden = true;
      const status = element("p", "helper"); status.setAttribute("role", "status");
      if (!state.config?.live_enabled) status.textContent = "Live generation is disabled. Restart the local playground with --allow-live and a configured PLAYGROUND_TOKEN.";
      const output = element("section", "buddy-live-result");
      cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
      form.append(element("p", "helper", "Generate a narration script and visual scene prompts for a question. This live lesson does not create images, audio, or video."), questionLabel, example, keyLabel, element("p", "helper", "Your question and key are sent to this server and OpenRouter. One call uses the openrouter/free model; provider limits and charges may apply."), run, cancel, status);
      body.append(form, output);
      form.addEventListener("submit", async (event) => {
        event.preventDefault(); if (saved.controller) return;
        const text = question.value.trim(); if (!text || !key.value.trim()) { status.textContent = "Enter a question and OpenRouter key."; return; }
        saved.controller = new AbortController(); saved.job = state.public ? newJobId() : "";
        const headers = { "X-OpenRouter-Key": key.value.trim() }; if (saved.job) headers["X-Job-Id"] = saved.job;
        run.disabled = true; example.disabled = true; cancel.hidden = !state.public; status.textContent = "Creating the lesson…"; clear(output);
        try {
          const response = await call("/api/case-studies/whybuddy-lesson", { method: "POST", headers, signal: saved.controller.signal, body: JSON.stringify({ question: text }) });
          if (viewVersion !== caseViewVersion) return;
          $("quota-left").textContent = response.quota.remaining;
          const lesson = response.result;
          const narration = element("section", "buddy-narration"); narration.append(element("h3", "", "Narration script"), element("p", "", lesson.script));
          const scenes = element("ol", "buddy-prompts");
          lesson.imagePrompts.forEach((prompt) => { const scene = element("li", ""); scene.textContent = prompt; scenes.append(scene); });
          output.append(element("span", "tiny-label", "YOUR LESSON"), element("h3", "", lesson.question), narration, element("h3", "", "Visual scene prompts"), scenes, element("p", "helper", "Review the explanation and scene descriptions before sharing them with children."));
          status.textContent = "Lesson ready.";
        } catch (error) { if (viewVersion === caseViewVersion) status.textContent = error.name === "AbortError" ? "Lesson cancelled." : error.message; }
        finally { saved.controller = null; saved.job = ""; key.value = ""; run.disabled = !state.config?.live_enabled; example.disabled = false; cancel.hidden = true; }
      });
      return;
    }
    if (study.directory === "prompt_forge" && tab === "Sample result") {
      const status = element("p", "helper", "Loading the saved review…"); body.append(status);
      try {
        const sample = await call("/api/case-studies/prompt-sample");
        if (viewVersion !== caseViewVersion) return;
        clear(body);
        const input = element("div", "forge-input-preview");
        input.append(element("span", "tiny-label", "ORIGINAL REQUEST"), element("p", "", sample.prompt));
        const review = element("div", "forge-review"); renderPromptReview(review, sample.analysis);
        body.append(element("p", "helper", "Saved historical review. Its suggested technologies and features are examples, not requirements."), input, review);
      } catch (error) { if (viewVersion === caseViewVersion) status.textContent = `Could not load the sample: ${error.message}`; }
      return;
    }
    if (study.directory === "prompt_forge" && tab === "Try it") {
      const saved = caseRuns.prompt_forge ||= { input: "", outputs: [], live: false };
      if (!saved.legacy) {
        const form = element("form", "forge-form");
        const label = element("label", "field-label", "YOUR SOFTWARE REQUEST");
        const prompt = element("textarea"); prompt.rows = 6; prompt.maxLength = 2000; prompt.required = true;
        prompt.placeholder = "e.g. Build a portfolio website for my software projects."; prompt.value = saved.forgeDraft || ""; label.append(prompt);
        prompt.addEventListener("input", () => { saved.forgeDraft = prompt.value; });
        const example = element("button", "secondary-button", "Fill in an example"); example.type = "button";
        example.addEventListener("click", () => { prompt.value = "Build me a portfolio webpage for software engineering purpose."; saved.forgeDraft = prompt.value; });
        const keyLabel = element("label", "field-label", "OPENROUTER API KEY");
        const key = element("input", "case-api-key"); key.type = "password"; key.required = true; key.maxLength = 512; key.autocomplete = "off"; key.placeholder = "Enter your OpenRouter API key"; keyLabel.append(key);
        const run = element("button", "primary-button", "Review my request →"); run.type = "submit"; run.disabled = !state.config?.live_enabled;
        const cancel = element("button", "secondary-button", "Cancel run"); cancel.type = "button"; cancel.hidden = true;
        const status = element("p", "helper"); status.setAttribute("role", "status");
        if (!state.config?.live_enabled) status.textContent = "Live generation is disabled. Restart the local playground with --allow-live and a configured PLAYGROUND_TOKEN.";
        const result = element("section", "forge-review");
        const legacy = element("button", "secondary-button", "Open guided multi-agent walkthrough"); legacy.type = "button";
        legacy.addEventListener("click", () => { if (!saved.controller) { saved.legacy = true; void showCaseTab(study, spec, tab, body, selectTab); } });
        cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
        form.append(element("p", "helper", "Describe what you want to build. The reviewer returns a score, issues, suggestions, and a revised prompt."), label, example, keyLabel, element("p", "helper", "Your request and key are sent to this server and OpenRouter. One model request is made; free-tier limits and provider charges may apply."), run, cancel, status);
        body.append(form, result, legacy);
        form.addEventListener("submit", async (event) => {
          event.preventDefault(); if (saved.controller) return;
          const text = prompt.value.trim(); if (!text || !key.value.trim()) { status.textContent = "Enter a request and OpenRouter key."; return; }
          if (new TextEncoder().encode(JSON.stringify({ prompt: text })).length > 4000) { status.textContent = "Please shorten the request."; return; }
          saved.controller = new AbortController(); saved.job = state.public ? newJobId() : "";
          const headers = { "X-OpenRouter-Key": key.value.trim() }; if (saved.job) headers["X-Job-Id"] = saved.job;
          run.disabled = true; example.disabled = true; legacy.disabled = true; cancel.hidden = !state.public; status.textContent = "Reviewing your request…"; clear(result);
          try {
            const response = await call("/api/case-studies/prompt-review", { method: "POST", headers, signal: saved.controller.signal, body: JSON.stringify({ prompt: text }) });
            if (viewVersion !== caseViewVersion) return;
            $("quota-left").textContent = response.quota.remaining; renderPromptReview(result, response.result); status.textContent = "Review complete.";
          } catch (error) { if (viewVersion === caseViewVersion) status.textContent = error.name === "AbortError" ? "Review cancelled." : error.message; }
          finally { saved.controller = null; saved.job = ""; key.value = ""; run.disabled = !state.config?.live_enabled; example.disabled = false; legacy.disabled = false; cancel.hidden = true; }
        });
        return;
      }
    }
    if (study.directory === "loop_tool_agent" && tab === "Sample result") {
      const status = element("p", "helper", "Loading sample result…"); body.append(status);
      try {
        const sample = await call("/api/case-studies/math-sample");
        if (viewVersion !== caseViewVersion) return;
        clear(body);
        body.append(element("span", "tiny-label", "ILLUSTRATIVE SAMPLE"), element("h3", "", sample.problem), element("p", "helper", sample.notice), element("p", "helper", `Original run budget: ${sample.budget_seconds} seconds`), element("h4", "", "Attempts"));
        function table(headers, rows) {
          const wrapper = element("div", "math-table-scroll"); const tableElement = element("table", "math-table");
          const head = element("thead"); const heading = element("tr"); headers.forEach((label) => heading.append(element("th", "", label))); head.append(heading);
          const tbody = element("tbody"); rows.forEach((values) => { const row = element("tr"); values.forEach((value) => row.append(element("td", "", String(value)))); tbody.append(row); });
          tableElement.append(head, tbody); wrapper.append(tableElement); return wrapper;
        }
        body.append(table(["Attempt", "Response length", "Python calls", "Python errors", "Entropy", "Answer"], sample.attempts.map((row) => [row.attempt, row.response_length, row.python_calls, row.python_errors, row.entropy.toFixed(3), row.answer])), element("h4", "", "Answer votes"), table(["Answer", "Votes", "Score"], sample.votes.map((row) => [row.answer, row.votes, row.score])), element("p", "math-final-answer", `Final answer: ${sample.final_answer}`));
      } catch (error) { if (viewVersion === caseViewVersion) status.textContent = `Could not load the sample: ${error.message}`; }
      return;
    }
    if (study.directory === "loop_tool_agent" && tab === "Try it") {
      const saved = caseRuns.loop_tool_agent ||= { input: "", outputs: [], live: false };
      const form = element("form", "math-agent-form");
      const datasetLabel = element("label", "field-label", "DATASET QUESTION");
      const dataset = element("select"); dataset.append(new Option("Choose a question or enter your own", "")); datasetLabel.append(dataset);
      const questionLabel = element("label", "field-label", "QUESTION");
      const question = element("textarea"); question.rows = 5; question.maxLength = 1000; question.required = true; question.placeholder = "Select a dataset question, or type your own math question…"; question.value = saved.question || ""; questionLabel.append(question);
      const keyLabel = element("label", "field-label", "OPENROUTER API KEY");
      const key = element("input", "case-api-key"); key.type = "password"; key.autocomplete = "off"; key.maxLength = 512; key.required = true; key.placeholder = "Enter your OpenRouter API key"; keyLabel.append(key);
      const submit = element("button", "primary-button", "Run one question →"); submit.type = "submit"; submit.disabled = !state.config?.live_enabled;
      const cancel = element("button", "secondary-button", "Cancel run"); cancel.type = "button"; cancel.hidden = true;
      const status = element("p", "helper"); status.setAttribute("role", "status");
      if (!state.config?.live_enabled) status.textContent = "Live generation is disabled. Restart the local playground with --allow-live and a configured PLAYGROUND_TOKEN.";
      const output = element("section", "math-live-output");
      void call("/api/case-studies/math-problems").then((result) => {
        if (viewVersion !== caseViewVersion) return;
        for (const problem of result.problems) { const option = new Option(`Question ${problem.id}`, String(problem.id)); option.dataset.question = problem.question; dataset.append(option); }
        if (saved.datasetId) dataset.value = saved.datasetId;
      }).catch((error) => { if (viewVersion === caseViewVersion) status.textContent = `Could not load dataset: ${error.message}`; });
      dataset.addEventListener("change", () => { saved.datasetId = dataset.value; question.value = dataset.selectedOptions[0]?.dataset.question || ""; saved.question = question.value; });
      question.addEventListener("input", () => { saved.question = question.value; if (dataset.value && dataset.selectedOptions[0]?.dataset.question !== question.value) { dataset.value = ""; saved.datasetId = ""; } });
      cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
      form.append(element("p", "helper", "Choose one of the 50 dataset questions or enter your own. The model can use a restricted arithmetic calculator; it cannot run Python. Some advanced questions may be beyond this tool."), datasetLabel, questionLabel, keyLabel, element("p", "helper", "Your question and key are sent to this server and OpenRouter. The run uses up to four model requests."), submit, cancel, status);
      body.append(form, output);
      form.addEventListener("submit", async (event) => {
        event.preventDefault(); if (saved.controller) return;
        const problem = question.value.trim(); if (!problem || !key.value.trim()) { status.textContent = "Enter a question and OpenRouter API key."; return; }
        saved.controller = new AbortController(); saved.job = state.public ? newJobId() : "";
        const headers = { "X-OpenRouter-Key": key.value.trim() }; if (saved.job) headers["X-Job-Id"] = saved.job;
        submit.disabled = true; dataset.disabled = true; cancel.hidden = !state.public; status.textContent = "Running the model and calculator…"; clear(output);
        try {
          const response = await call("/api/case-studies/math-run", { method: "POST", headers, signal: saved.controller.signal, body: JSON.stringify({ question: problem, dataset_id: dataset.value ? Number(dataset.value) : null }) });
          if (viewVersion !== caseViewVersion) return;
          $("quota-left").textContent = response.quota.remaining;
          const result = response.result;
          output.append(element("h3", "", "Run log"));
          const log = element("ol", "math-events");
          result.events.forEach((event) => {
            const item = element("li", "math-event");
            item.append(element("strong", "", `Turn ${event.turn} · ${event.event.replaceAll("_", " ")}`));
            item.append(element("p", "", event.event === "calculator" ? `${event.expression} = ${event.result}` : event.detail)); log.append(item);
          });
          output.append(log, element("h3", "", "Final answer"), element("p", "math-final-answer", result.answer || "No answer before the turn limit."), element("p", "helper", result.tool_calls ? `Calculator calls: ${result.tool_calls}. A calculator call does not independently prove the final answer.` : "The model did not use the calculator; the answer is unverified."));
          if (result.expected !== null) output.append(element("p", "helper", `Dataset answer: ${result.expected} · ${result.matches_expected === null ? "Not checked" : result.matches_expected ? "Exact match" : "Does not match"}`));
          status.textContent = "Run complete.";
        } catch (error) { if (viewVersion === caseViewVersion) status.textContent = error.name === "AbortError" ? "Run cancelled." : error.message; }
        finally { saved.controller = null; saved.job = ""; key.value = ""; submit.disabled = !state.config?.live_enabled; dataset.disabled = false; cancel.hidden = true; }
      });
      return;
    }
    if (study.directory === "citizen_assist" && tab === "Sample result") {
      const status = element("p", "helper", "Loading example conversations…"); body.append(status);
      try {
        const examples = await call("/api/case-studies/civic-examples");
        if (viewVersion !== caseViewVersion) return;
        clear(body); body.append(element("p", "helper", examples.notice));
        const controls = element("div", "civic-scenarios"); const description = element("p", "helper");
        const transcript = element("div", "civic-transcript");
        const buttons = [];
        examples.scenarios.forEach((scenario) => {
          const button = element("button", "secondary-button", scenario.label); button.type = "button";
          button.addEventListener("click", () => {
            buttons.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            description.textContent = scenario.description; renderCivicMessages(transcript, scenario.messages);
          });
          buttons.push(button); controls.append(button);
        });
        body.append(controls, description, transcript); buttons[0]?.click();
      } catch (error) { if (viewVersion === caseViewVersion) status.textContent = `Could not load examples: ${error.message}`; }
      return;
    }
    if (study.directory === "citizen_assist" && tab === "Try it") {
      const saved = caseRuns.citizen_assist ||= { input: "", outputs: [], live: false };
      saved.civicTurns ||= [];
      const form = element("form", "civic-chat-form");
      const settings = element("div", "civic-settings");
      const providerLabel = element("label", "field-label", "MODEL PROVIDER");
      const provider = element("select"); provider.append(new Option("OpenRouter · automatic free model", "openrouter"), new Option("Groq · Llama 3.1 8B Instant", "groq")); providerLabel.append(provider);
      const keyLabel = element("label", "field-label", "PROVIDER API KEY");
      const key = element("input", "case-api-key"); key.type = "password"; key.required = true; key.maxLength = 512; key.autocomplete = "off"; key.placeholder = "Enter your provider API key"; keyLabel.append(key);
      provider.addEventListener("change", () => { key.value = ""; });
      settings.append(providerLabel, keyLabel);
      const messages = element("div", "civic-transcript"); messages.setAttribute("aria-live", "polite");
      const refresh = () => renderCivicMessages(messages, saved.civicTurns);
      const promptLabel = element("label", "field-label", "YOUR MESSAGE");
      const prompt = element("textarea"); prompt.rows = 3; prompt.maxLength = 600; prompt.required = true; prompt.placeholder = "Ask about transit, report a broken streetlight, or say hello…"; promptLabel.append(prompt);
      const actions = element("div", "civic-actions");
      const send = element("button", "primary-button", "Send message →"); send.type = "submit"; send.disabled = !state.config?.live_enabled;
      const reset = element("button", "secondary-button", "New conversation"); reset.type = "button";
      const cancel = element("button", "secondary-button", "Cancel"); cancel.type = "button"; cancel.hidden = true;
      const status = element("p", "helper"); status.setAttribute("role", "status");
      if (!state.config?.live_enabled) status.textContent = "Live generation is disabled. Restart the local playground with --allow-live and a configured PLAYGROUND_TOKEN.";
      reset.addEventListener("click", () => { saved.civicTurns = []; prompt.value = ""; refresh(); });
      cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
      actions.append(send, reset, cancel);
      form.append(element("p", "helper", "Demo information and agency routes are fictional. No reports are submitted. Your conversation and key are sent to the selected provider; free-tier limits and provider charges may apply."), settings, messages, promptLabel, actions, status);
      body.append(form); refresh();
      form.addEventListener("submit", async (event) => {
        event.preventDefault(); if (saved.controller) return;
        const text = prompt.value.trim(); if (!text || !key.value.trim()) { status.textContent = "Enter a message and provider API key."; return; }
        let history = saved.civicTurns.slice(-6).map((turn) => ({ role: turn.role, content: turn.text.slice(0, 600) }));
        const payload = () => JSON.stringify({ message: text, provider: provider.value, history });
        while (history.length && new TextEncoder().encode(payload()).length > 3900) history = history.slice(1);
        if (new TextEncoder().encode(payload()).length > 3900) { status.textContent = "Please shorten your message."; return; }
        const requestBody = payload();
        saved.civicTurns.push({ role: "user", text }); prompt.value = ""; refresh();
        send.disabled = true; reset.disabled = true; provider.disabled = true; cancel.hidden = !state.public; status.textContent = "Thinking…";
        saved.controller = new AbortController(); saved.job = state.public ? newJobId() : "";
        const headers = { "X-Civic-Key": key.value.trim() }; if (saved.job) headers["X-Job-Id"] = saved.job;
        try {
          const response = await call("/api/case-studies/civic-chat", { method: "POST", headers, signal: saved.controller.signal, body: requestBody });
          saved.civicTurns.push({ role: "assistant", text: response.result.reply, metadata: response.result.metadata });
          if (viewVersion === caseViewVersion) { $("quota-left").textContent = response.quota.remaining; status.textContent = ""; refresh(); }
        } catch (error) {
          saved.civicTurns.pop();
          if (viewVersion === caseViewVersion) { prompt.value = text; status.textContent = error.name === "AbortError" ? "Message cancelled." : error.message; refresh(); }
        } finally { saved.job = ""; saved.controller = null; send.disabled = !state.config?.live_enabled; reset.disabled = false; provider.disabled = false; cancel.hidden = true; }
      });
      return;
    }
    if (tab === "Try it" && study.directory === "autonomous_debate") {
      const saved = caseRuns.autonomous_debate ||= { input: "", outputs: [], live: false };
      const form = element("form", "debate-form");
      const motionLabel = element("label", "field-label", "DEBATE MOTION");
      const motion = element("input"); motion.required = true; motion.maxLength = 200;
      motion.placeholder = "e.g. Should our school create a community garden?"; motion.value = saved.draft || ""; motionLabel.append(motion);
      const sourceLabel = element("label", "field-label", "SOURCE MATERIAL");
      const source = element("textarea"); source.required = true; source.maxLength = 2500; source.rows = 6;
      source.placeholder = "Paste facts or an excerpt that both speakers can use…"; source.value = saved.sourceDraft || ""; sourceLabel.append(source);
      motion.addEventListener("input", () => { saved.draft = motion.value; });
      source.addEventListener("input", () => { saved.sourceDraft = source.value; });
      const example = element("button", "secondary-button", "Fill in an example"); example.type = "button";
      example.addEventListener("click", () => {
        motion.value = "Should our school create a community garden?";
        source.value = "A school has an unused courtyard. Teachers say students could use a garden for lessons; the school would need volunteers to maintain it and a budget for supplies. These are fictional details for this example.";
        saved.draft = motion.value; saved.sourceDraft = source.value;
      });
      const keyFields = element("div", "debate-key-fields");
      const modelLabel = element("label", "field-label", "OPENROUTER API KEY");
      const modelKey = element("input", "case-api-key"); modelKey.type = "password"; modelKey.required = true; modelKey.autocomplete = "off"; modelKey.maxLength = 512; modelKey.placeholder = "Enter your OpenRouter key"; modelLabel.append(modelKey);
      const ttsLabel = element("label", "field-label", "TTS.AI API KEY");
      const ttsKey = element("input", "case-api-key"); ttsKey.type = "password"; ttsKey.required = true; ttsKey.autocomplete = "off"; ttsKey.maxLength = 512; ttsKey.placeholder = "Enter your TTS.ai key"; ttsLabel.append(ttsKey);
      keyFields.append(modelLabel, ttsLabel);
      const submit = element("button", "primary-button", "Generate debate and audio →"); submit.type = "submit";
      submit.disabled = !state.config?.live_enabled;
      const cancel = element("button", "secondary-button", "Cancel run"); cancel.type = "button"; cancel.hidden = true;
      const status = element("p", "helper"); status.setAttribute("role", "status");
      if (!state.config?.live_enabled) status.textContent = "Live generation is disabled. Restart the local playground with --allow-live and a configured PLAYGROUND_TOKEN.";
      const resultArea = element("div", "debate-live-result");
      form.append(element("p", "", "Create a new debate from your own source. Each run uses OpenRouter for seven turns and TTS.ai to create audio."), motionLabel, sourceLabel, element("p", "helper", "Provide the source text itself, rather than only a link. The model will treat it as supplied context."), example, keyFields, element("p", "helper", "Your source and keys are sent to this server. The source is sent to OpenRouter, and generated text is sent to TTS.ai. Provider charges may apply."), submit, cancel, status);
      body.append(form, resultArea);
      cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (saved.controller) return;
        const input = { motion: motion.value.trim(), source: source.value.trim() };
        if (!input.motion || !input.source || !modelKey.value.trim() || !ttsKey.value.trim()) { status.textContent = "Complete all four fields to continue."; return; }
        if (new TextEncoder().encode(JSON.stringify(input)).length > 4000) { status.textContent = "The source is too long in bytes. Please shorten it."; return; }
        submit.disabled = true; example.disabled = true; cancel.hidden = !state.public; clear(resultArea);
        status.textContent = "Generating seven debate turns and audio. This may take several minutes…";
        saved.controller = new AbortController(); saved.job = state.public ? newJobId() : "";
        const headers = { "X-OpenRouter-Key": modelKey.value.trim(), "X-TTS-Key": ttsKey.value.trim() };
        if (saved.job) headers["X-Job-Id"] = saved.job;
        try {
          const response = await call("/api/case-studies/debate", { method: "POST", headers, signal: saved.controller.signal, body: JSON.stringify(input) });
          if (viewVersion !== caseViewVersion) return;
          $("quota-left").textContent = response.quota.remaining;
          const result = response.result;
          const binary = atob(result.audio_base64); const bytes = new Uint8Array(binary.length);
          for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
          const url = URL.createObjectURL(new Blob([bytes], { type: "audio/mpeg" })); caseMediaUrls.push(url);
          const audio = element("audio", "debate-player"); audio.controls = true; audio.src = url; audio.setAttribute("aria-label", "Generated debate audio");
          const download = element("a", "secondary-button", "Download audio"); download.href = url; download.download = "debate.mp3";
          const transcript = element("ol", "debate-transcript");
          result.transcript.forEach((turn) => {
            const item = element("li", "debate-turn"); const heading = element("div", "debate-turn-heading");
            heading.append(element("strong", "", turn.speaker), element("span", "debate-phase", turn.phase.toLowerCase()));
            item.append(heading, element("p", "", turn.text)); transcript.append(item);
          });
          audio.addEventListener("timeupdate", () => {
            result.timeline.forEach((entry, i) => transcript.children[i]?.classList.toggle("is-speaking", audio.currentTime >= entry.start_seconds && audio.currentTime < entry.end_seconds));
          });
          resultArea.append(element("h3", "", "Your debate"), element("p", "debate-output-topic", result.topic), audio, download, element("h4", "", "Transcript"), element("p", "helper", "Speaker highlighting follows the measured audio segments."), transcript);
          status.textContent = "Debate and audio are ready.";
        } catch (error) { if (viewVersion === caseViewVersion) status.textContent = error.name === "AbortError" ? "Run cancelled." : error.message; }
        finally { saved.job = ""; saved.controller = null; modelKey.value = ""; ttsKey.value = ""; submit.disabled = !state.config?.live_enabled; example.disabled = false; cancel.hidden = true; }
      });
      return;
    }
    if (tab === "Try it" && caseSteps[study.directory]) {
      const saved = caseRuns[study.directory] ||= { input: "", outputs: [], live: false };
      if (study.directory === "prompt_forge") {
        const back = element("button", "secondary-button", "← Back to prompt review"); back.type = "button";
        back.addEventListener("click", () => { if (!saved.controller) { saved.legacy = false; void showCaseTab(study, spec, tab, body, selectTab); } });
        body.append(back, element("p", "helper", "Guided walkthrough: run clarification, drafting, and review as separate steps."));
      }
      saved.conversation ||= [];
      const mode = element("select"); mode.setAttribute("aria-label", "PromptForge workflow");
      if (study.directory === "prompt_forge") {
        mode.append(new Option("Multi-agent walkthrough", "prompt_forge"), new Option("Single-agent review", "prompt_forge_single"));
        mode.value = saved.workflow || "prompt_forge";
      }
      const workflow = () => study.directory === "prompt_forge" ? mode.value : study.directory;
      const workflowSteps = () => {
        const isLive = saved.outputs.length ? saved.live : live.checked;
        if (study.directory === "whybuddy" && isLive) return ["Generate lesson and image prompts"];
        if (study.directory === "citizen_assist") return ["Review report and route"];
        return caseSteps[workflow()];
      };
      const inputLabel = element("label", "field-label", "YOUR INPUT");
      const input = element("textarea"); input.rows = 4; input.maxLength = 250;
      input.value = saved.draft ?? saved.input; input.placeholder = "Enter your scenario";
      if (study.directory === "whybuddy" && !input.value) input.value = "Why do bees make honey?";
      inputLabel.append(input);
      const sourceLabel = element("label", "field-label", "SOURCE BRIEF");
      const source = element("textarea"); source.rows = 5; source.maxLength = 650;
      source.placeholder = "Paste the source material for the debate";
      source.value = saved.sourceDraft ?? saved.source ?? ""; sourceLabel.append(source);
      input.addEventListener("input", () => { saved.draft = input.value; });
      source.addEventListener("input", () => { saved.sourceDraft = source.value; });
      const prepared = element("button", "secondary-button", "Use prepared brief"); prepared.type = "button";
      prepared.addEventListener("click", () => { source.value = "A school is considering rules on phone use during lessons. Staff report distractions, while families want a way to contact students."; saved.sourceDraft = source.value; });
      const liveLabel = element("label", "toggle-row");
      const live = element("input"); live.type = "checkbox"; live.checked = saved.liveDraft ?? saved.live;
      live.disabled = !state.config?.live_enabled;
      liveLabel.append(live, element("span", "toggle-track"), element("span", "", "Live model (your OpenRouter key)"));
      const key = element("input", "case-api-key"); key.type = "password"; key.autocomplete = "off";
      key.placeholder = "OpenRouter API key for this run"; key.setAttribute("aria-label", "OpenRouter API key"); key.value = saved.key || ""; key.hidden = !live.checked;
      live.addEventListener("change", () => { saved.liveDraft = live.checked; key.hidden = !live.checked; });
      key.addEventListener("input", () => { saved.key = key.value; });
      const steps = element("div", "trace-list");
      const followUp = element("div");
      const relatedCode = element("div", "case-related-code");
      const next = element("button", "secondary-button", "Next step"); next.type = "button";
      const all = element("button", "primary-button", "Play to end"); all.type = "button";
      const reset = element("button", "secondary-button", "Start over"); reset.type = "button";
      const cancel = element("button", "secondary-button", "Cancel run"); cancel.type = "button"; cancel.hidden = true;
      function updateSteps() {
        clear(steps);
        clear(followUp);
        saved.conversation.forEach((turn) => {
          const item = element("div", "trace-item");
          item.append(element("strong", "", turn.role), element("p", "", turn.text));
          steps.append(item);
        });
        saved.outputs.forEach((output, index) => {
          const item = element("div", "trace-item");
          item.append(element("strong", "", workflowSteps()[index]));
          if (study.directory === "citizen_assist") {
            try {
              const result = JSON.parse(output);
              const decision = result.decision || {};
              const lines = [decision.response, decision.follow_up_question, result.route?.agency_name && `Suggested agency: ${result.route.agency_name}`, result.routing_status && `Status: ${result.routing_status.replaceAll("_", " ")}`].filter(Boolean);
              item.append(element("p", "", lines.join("\n") || output));
            } catch { item.append(element("p", "", output)); }
          } else if (study.directory === "whybuddy" && (saved.live || index === 2)) {
            try {
              const lesson = JSON.parse(output);
              if (saved.live) item.append(element("h4", "", "Lesson script"), element("p", "", lesson.script));
              const slides = element("ol", "case-slides");
              (saved.live ? lesson.image_prompts : lesson).forEach((prompt) => slides.append(element("li", "", prompt)));
              item.append(element("h4", "", "Illustration prompts"), slides);
            } catch { item.append(element("p", "", output)); }
          } else if (study.directory === "prompt_forge" && saved.live && workflow() === "prompt_forge_single") {
            try {
              const review = JSON.parse(output);
              item.append(element("p", "", `Score: ${review.score}/100`), element("h4", "", "Improved prompt"), element("p", "", review.improvedPrompt));
              (review.issues || []).forEach((issue) => item.append(element("p", "", `${issue.severity}: ${issue.title} — ${issue.description}`)));
            } catch { item.append(element("p", "", output)); }
          } else item.append(element("p", "", output));
          const codeLink = element("button", "secondary-button", "View related reference code");
          codeLink.type = "button";
          codeLink.addEventListener("click", () => { void showCaseGuide(study, relatedCode, workflow().startsWith("prompt_forge") ? (saved.live && workflow() === "prompt_forge" ? "prompt_agents" : !saved.live ? "prompt_review" : "ref:analyze_prompt") : study.directory === "autonomous_debate" ? "debate" : study.directory === "citizen_assist" ? (saved.live ? "ref:generate_decision" : "civic_offline") : study.directory === "whybuddy" ? (saved.live ? "ref:generate_lesson" : "ref:replay") : "workflow", workflowSteps()[index]).catch((error) => showToast(error.message)); });
          item.append(codeLink);
          steps.append(item);
        });
        if (study.directory === "citizen_assist" && saved.outputs.length) {
          try {
            const result = JSON.parse(saved.outputs[saved.outputs.length - 1]);
            if (result.decision?.follow_up_question && !result.decision.ready_for_submission) {
              const label = element("label", "field-label", result.decision.follow_up_question);
              const answer = element("input"); answer.maxLength = 150; label.append(answer);
              const submit = element("button", "secondary-button", "Continue conversation"); submit.type = "button";
              submit.addEventListener("click", () => {
                if (!answer.value.trim()) { showToast("Enter your answer first."); return; }
                // A live follow-up can ask about any missing field, not just location.
                // Keep the question with the answer so the structured reviewer has context.
                const field = result.decision.category === "NONE" ? "Details" : "Location";
                const addition = saved.live
                  ? `\nFollow-up question: ${result.decision.follow_up_question}\nUser answer: ${answer.value.trim()}`
                  : `\n${field}: ${answer.value.trim()}`;
                const combined = `${saved.input}${addition}`;
                if (combined.length > 1000) { showToast("The conversation is too long. Start a new report."); return; }
                if (!saved.conversation.length) saved.conversation.push({ role: "Your report", text: saved.input });
                if (result.decision.response) saved.conversation.push({ role: "Civic Chatbot", text: result.decision.response });
                saved.conversation.push({ role: "Civic Chatbot", text: result.decision.follow_up_question });
                saved.conversation.push({ role: "Your answer", text: answer.value.trim() });
                input.value = combined; saved.draft = combined;
                saved.outputs = []; saved.input = ""; updateSteps(); void run(false);
              });
              followUp.append(label, submit);
            }
          } catch { /* The response is displayed above even if it is not JSON. */ }
        }
        next.disabled = Boolean(saved.controller) || saved.outputs.length >= workflowSteps().length;
        all.disabled = next.disabled;
        reset.disabled = Boolean(saved.controller);
        mode.disabled = Boolean(saved.controller);
        cancel.hidden = !saved.controller;
      }
      async function runStep() {
        const text = input.value.trim();
        if (!text) throw new Error("Enter a scenario first.");
        if (live.checked && !key.value.trim()) throw new Error("Enter your OpenRouter key for live mode.");
        if (study.directory === "autonomous_debate" && !source.value.trim()) throw new Error("Add source material or choose the prepared brief.");
        if (saved.outputs.length && (text !== saved.input || live.checked !== saved.live)) throw new Error("Start over after changing the input or mode.");
        if (saved.outputs.length && study.directory === "autonomous_debate" && source.value !== saved.source) throw new Error("Start over after changing the source brief.");
        saved.input = text; saved.live = live.checked; saved.workflow = workflow();
        saved.source = source.value;
        const caseInput = study.directory === "autonomous_debate" ? `Motion: ${text}\nSource: ${source.value.trim()}` : text;
        const payload = JSON.stringify({ case: workflow(), step: saved.outputs.length, input: caseInput, previous: saved.outputs.map((value) => value.slice(0, 600)) });
        if (new TextEncoder().encode(payload).length > 2900) throw new Error("Shorten the input to continue this run.");
        const job = state.public ? newJobId() : "";
        const headers = state.public ? { "X-Job-Id": job } : {};
        if (live.checked && key.value) headers["X-OpenRouter-Key"] = key.value;
        saved.job = job;
        const response = await call("/api/run", { method: "POST", headers, signal: saved.controller.signal, body: JSON.stringify({ example_id: "case_workflow_step", value: payload, live: live.checked, model: "openrouter/free" }) });
        saved.job = "";
        saved.outputs.push(response.result.output); saved.refresh?.();
      }
      async function run(continuous) {
        next.disabled = true; all.disabled = true; reset.disabled = true; cancel.hidden = false;
        saved.controller = new AbortController();
        mode.disabled = true;
        try { do { await runStep(); } while (continuous && saved.outputs.length < workflowSteps().length); }
        catch (error) { if (error.name !== "AbortError") showToast(error.message); }
        finally { saved.job = ""; saved.controller = null; saved.refresh?.(); }
      }
      next.addEventListener("click", () => { void run(false); });
      all.addEventListener("click", () => { void run(true); });
      reset.addEventListener("click", () => { saved.outputs = []; saved.conversation = []; saved.input = ""; saved.draft = ""; saved.key = ""; input.value = ""; key.value = ""; updateSteps(); });
      mode.addEventListener("change", () => { saved.outputs = []; saved.workflow = mode.value; updateSteps(); });
      cancel.addEventListener("click", () => cancelJob(saved.controller, saved.job));
      const work = element("div", "case-workspace");
      const transcript = element("div", "case-transcript"); transcript.append(steps, followUp);
      relatedCode.append(element("p", "helper", "Choose a step’s code link to inspect the implementation."));
      work.append(transcript, relatedCode);
      body.append(element("p", "", "Guided offline steps use saved data or deterministic rules. Live steps use a model."), inputLabel, liveLabel, key, next, all, reset, cancel, work);
      if (study.directory === "prompt_forge") inputLabel.before(mode);
      if (study.directory === "autonomous_debate") { inputLabel.firstChild.textContent = "DEBATE MOTION"; input.maxLength = 200; inputLabel.after(sourceLabel, prepared); }
      saved.refresh = updateSteps;
      updateSteps(); return;
    }
    if (tab === "Overview") {
      try {
        const response = await call("/api/case-studies/overviews");
        if (viewVersion !== caseViewVersion) return;
        const overview = response.overviews[study.directory];
        if (overview) {
          const content = renderLesson(overview); content.classList.add("case-overview-markdown"); body.append(content);
        } else {
          body.append(element("p", "", study.intro), element("h3", "", "How it works"));
          const flow = element("ol", "case-flow"); study.flow.forEach((step) => flow.append(element("li", "", step)));
          body.append(flow, element("h3", "", "Example result"), element("p", "case-overview-example", study.preview));
        }
      } catch (error) {
        if (viewVersion === caseViewVersion) body.append(element("p", "helper", `Could not load the overview: ${error.message}`));
        return;
      }
      const tryIt = element("button", "primary-button", "Try it →");
      tryIt.type = "button";
      tryIt.addEventListener("click", () => { selectTab("Try it"); });
      const sample = element("button", "secondary-button", "See sample result");
      sample.addEventListener("click", () => { selectTab("Sample result"); });
      body.append(tryIt, sample); return;
    }
    if (tab === "Code") {
      try {
        if (["autonomous_debate", "citizen_assist", "loop_tool_agent", "prompt_forge", "whybuddy"].includes(study.directory)) {
          await loadCaseSources();
          if (viewVersion !== caseViewVersion) return;
          const isDebate = study.directory === "autonomous_debate";
          const isMath = study.directory === "loop_tool_agent";
          const isForge = study.directory === "prompt_forge";
          const isBuddy = study.directory === "whybuddy";
          const workflow = (caseSources[study.directory] || []).find((file) => file.name === (isDebate ? "debate_workflow.py" : isMath ? "one_question.py" : isForge ? "prompt_workflow.py" : isBuddy ? "lesson_workflow.py" : "chat_workflow.py"));
          body.append(element("h3", "", isDebate ? "From research input to debate audio" : isMath ? "Run one question" : isForge ? "From request to reviewed prompt" : isBuddy ? "From question to lesson" : "From message to chatbot reply"), element("p", "helper", isDebate ? "This runnable workflow generates a new transcript with OpenRouter and spoken audio with TTS.ai. The saved sample is a historical replay." : isMath ? "This runnable workflow selects one dataset question and records the model’s bounded calculator actions. It does not execute model-generated Python." : isForge ? "This runnable workflow sends one request to OpenRouter and validates the resulting prompt review. The instructions and schema are defined in run.py." : isBuddy ? "This runnable workflow uses OpenRouter to generate a lesson script and image prompts. The supporting run.py also contains the full local media pipeline." : "This workflow interprets each message, chooses an information, report, or chat path, and returns a reply with metadata."));
          if (workflow) body.append(createCodeViewer(workflow.source, "python", workflow.name));
        }
        body.append(element("h3", "", "Guided reference"));
        const guide = element("div"); body.append(guide); await showCaseGuide(study, guide);
        if (viewVersion !== caseViewVersion) return;
        if (study.directory === "citizen_assist" || study.directory === "loop_tool_agent") return;
        if (study.directory === "prompt_forge" || study.directory === "whybuddy") {
          const supporting = (caseSources[study.directory] || []).find((file) => file.name === "run.py");
          if (supporting) { const details = element("details", "pattern-details"); details.append(element("summary", "", study.directory === "whybuddy" ? "Full local media pipeline · run.py" : "Supporting instructions and schema · run.py"), createCodeViewer(supporting.source, "python", "run.py")); body.append(details); }
          return;
        }
        body.append(element("h3", "", study.directory === "autonomous_debate" ? "Supporting types" : "All Python files"));
        await loadCaseSources();
        if (viewVersion !== caseViewVersion) return;
        for (const file of caseSources[study.directory] || []) {
          if (study.directory === "autonomous_debate" && file.name !== "models.py") continue;
          const details = element("details", "pattern-details");
          details.append(element("summary", "", file.name), createCodeViewer(file.source, "python", file.name));
          body.append(details);
        }
      } catch (error) { body.append(element("p", "", error.message)); }
      return;
    }
    if (tab === "Sample result" && study.directory === "autonomous_debate") {
      const sample = element("div", "debate-sample");
      const status = element("p", "helper", "Loading saved debate…");
      sample.append(status); body.append(sample);
      try {
        const headers = state.public ? { "X-Job-Id": newJobId() } : {};
        const response = await call("/api/run", { method: "POST", headers, body: JSON.stringify({ example_id: spec.id, value: spec.default, live: false }) });
        if (viewVersion !== caseViewVersion) return;
        const { sample_input: input, metadata, topic, transcript } = JSON.parse(response.result.output);
        clear(sample);
        const inputSection = element("section", "debate-input");
        inputSection.append(element("span", "tiny-label", "SAMPLE INPUT"), element("h3", "debate-motion", input.debate.topic));
        const source = element("div", "debate-source");
        source.append(element("span", "tiny-label", "SOURCE"), element("strong", "", input.signal.title), element("p", "helper", `${input.signal.source} · ${input.signal.publishedAt}`));
        const background = element("div", "debate-background");
        background.append(element("span", "tiny-label", "BACKGROUND"), element("p", "", input.debate.background));
        const facts = element("ul", "debate-facts");
        input.facts.facts.forEach((fact) => facts.append(element("li", "", fact)));
        const factsSection = element("div", "debate-facts-section");
        factsSection.append(element("span", "tiny-label", "REVIEWED FACTS"), facts);
        const details = element("details", "pattern-details case-metadata");
        const metadataContent = element("pre", "response-text"); metadataContent.textContent = JSON.stringify(metadata, null, 2);
        details.append(element("summary", "", "View metadata"), element("p", "helper", "Additional fields from the research record, not used by the replay loader."), metadataContent);
        inputSection.append(source, background, factsSection, details);
        const outputSection = element("section", "debate-output");
        outputSection.append(element("span", "tiny-label", "SAMPLE OUTPUT"), element("h3", "", "Listen to the debate"), element("p", "debate-output-topic", topic));
        const audio = element("audio", "debate-player"); audio.controls = true; audio.preload = "metadata"; audio.setAttribute("aria-label", "Saved debate audio");
        const audioStatus = element("p", "helper", "Loading audio…");
        outputSection.append(audio, audioStatus, element("h4", "", "Transcript"), element("p", "helper", "Read along with the saved recording. The transcript is not time-synchronized."));
        const transcriptList = element("ol", "debate-transcript");
        transcript.forEach((turn) => {
          const item = element("li", "debate-turn");
          const heading = element("div", "debate-turn-heading");
          heading.append(element("strong", "", turn.speaker), element("span", "debate-phase", turn.phase.toLowerCase()));
          item.append(heading, element("p", "", turn.text)); transcriptList.append(item);
        });
        outputSection.append(transcriptList, element("p", "helper", "This historical model-generated debate contains positions that have not been independently verified."));
        sample.append(inputSection, outputSection);
        try {
          const mediaHeaders = state.token ? { Authorization: `Bearer ${state.token}` } : {};
          const media = await fetch("/api/case-studies/media/debate-audio", { headers: mediaHeaders });
          if (!media.ok) throw new Error("Saved audio is unavailable.");
          const blob = await media.blob();
          if (viewVersion !== caseViewVersion) return;
          const url = URL.createObjectURL(blob); caseMediaUrls.push(url); audio.src = url; audioStatus.remove();
        } catch (error) { if (viewVersion === caseViewVersion) audioStatus.textContent = error.message; }
      } catch (error) { if (viewVersion === caseViewVersion) { clear(sample); sample.append(element("p", "helper", `Could not load the saved debate: ${error.message}`)); } }
      return;
    }
    const run = element("button", "secondary-button", "Load saved example");
    const output = element("pre", "response-text");
    run.addEventListener("click", async () => {
      run.disabled = true; output.textContent = "Loading…";
      try {
        const headers = state.public ? { "X-Job-Id": newJobId() } : {};
        const result = await call("/api/run", { method: "POST", headers, body: JSON.stringify({ example_id: spec.id, value: spec.default, live: false }) });
        output.textContent = result.result.output;
      } catch (error) { output.textContent = error.message; }
      finally { run.disabled = false; }
    });
    body.append(element("p", "", "This is a saved example."), run, output);
    if (study.directory === "whybuddy") {
      const showMedia = element("button", "secondary-button", "Load saved media");
      showMedia.type = "button";
      const gallery = element("div", "case-media");
      showMedia.addEventListener("click", async () => {
        showMedia.disabled = true;
        const media = [["whybuddy-video", "video", "WhyBuddy saved lesson"], ["whybuddy-audio", "audio", "WhyBuddy narration"], ...Array.from({ length: 7 }, (_, index) => [`whybuddy-slide-${index}`, "img", `Lesson slide ${index + 1}`])];
        try {
          for (const [id, kind, label] of media) {
            const headers = state.token ? { Authorization: `Bearer ${state.token}` } : {};
            const response = await fetch(`/api/case-studies/media/${id}`, { headers });
            if (!response.ok) throw new Error("Saved media is unavailable.");
            const blob = await response.blob();
            if (viewVersion !== caseViewVersion) return;
            const url = URL.createObjectURL(blob); caseMediaUrls.push(url);
            const mediaElement = element(kind); mediaElement.src = url;
            if (kind === "img") { mediaElement.alt = label; mediaElement.loading = "lazy"; }
            else { mediaElement.controls = true; mediaElement.setAttribute("aria-label", label); }
            gallery.append(mediaElement);
          }
        } catch (error) { showToast(error.message); showMedia.disabled = false; }
      });
      body.append(showMedia, gallery);
    }
  }
  function populateCatalog() {
    const catalog = state.catalog;
    const playgroundExamples = catalog.examples.filter((example) => !example.id.startsWith("case_"));
    $("domain-count").textContent = String(new Set(catalog.patterns.map((p) => p.category)).size).padStart(2, "0");
    $("pattern-count").textContent = String(catalog.patterns.length).padStart(2, "0");
    $("pattern-total").textContent = `${catalog.patterns.length} PATTERNS`;
    $("demo-count").textContent = String(playgroundExamples.length).padStart(2, "0");
    const quick = $("quick-list"); clear(quick);
    playgroundExamples.slice(0, 4).forEach((spec, index) => {
      const button = element("button", "quick-item");
      button.append(element("span", "quick-num", String(index + 1).padStart(2, "0")));
      const middle = element("div"); middle.append(element("strong", "", spec.title)); middle.append(element("small", "", spec.category));
      button.append(middle, element("span", "arrow", "→"));
      button.addEventListener("click", () => { $("example-select").value = spec.id; updateExample(); go("playground"); });
      quick.append(button);
    });
    const filter = $("pattern-filter"); clear(filter); filter.append(new Option("All categories", ""));
    [...new Set(catalog.patterns.map((p) => p.category))].sort().forEach((c) => filter.append(new Option(c.replaceAll("_", " "), c)));
    if ([...filter.options].some((option) => option.value === "01_prompt_engineering")) filter.value = "01_prompt_engineering";
    const examples = $("example-select"); clear(examples);
    playgroundExamples.forEach((e) => examples.append(new Option(`${e.category} — ${e.title}`, e.id)));
    updateExample(); renderPatterns(); renderSdk(); renderCases(); populateCaseNavigation();
  }
  async function initialize() {
    try {
      const mode = await call("/api/mode");
      state.public = mode.mode === "public";
      if (state.public) {
        const session = await call("/api/session", { method: "POST", body: "{}" });
        state.token = session.token; state.lastActivity = Date.now();
        $("auth-button").hidden = true;
        $("workspace-label").textContent = "PUBLIC WORKSPACE";
        $("live-hint").textContent = "Uses your OpenRouter key and the selected free model";
        $("mode-label").textContent = "v0.8.0 · Public demo";
        $("quota-label").textContent = "Session call units";
        $("footer-label").textContent = "PUBLIC DEMO · APPROVED EXAMPLES ONLY · NO GENERATED CODE EXECUTES";
      }
      const [config, catalog] = await Promise.all([call("/api/settings"), call("/api/catalog")]);
      state.config = config; state.catalog = catalog;
      if (state.public && config.quota_scope === "instance") $("quota-label").textContent = "Instance budget (approx.)";
      $("mode-badge").textContent = config.live_enabled ? "LIVE ENABLED / OPT-IN" : "OFFLINE FIRST";
      $("connection").textContent = "Backend connected";
      $("quota-left").textContent = config.quotas.remaining;
      populateCatalog();
    } catch (err) { $("connection").textContent = "Connection unavailable"; showToast(err.message); }
  }
  void initialize();
})();
