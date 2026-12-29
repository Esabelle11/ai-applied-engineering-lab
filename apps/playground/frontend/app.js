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
    if (state.public) state.token = "";
    state.currentJob = "";
    $("openrouter-key").value = "";
    $("example-input").value = "";
    $("char-count").textContent = "0";
    clearResult();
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
  const titles = { overview: "Overview", patterns: "Pattern library", sdk: "Python SDK", playground: "Playground" };
  const format = (value) => value == null ? "N/A" : String(value);
  const tidy = (id) => id.replaceAll("_", " ").replace(/\b\w/g, (s) => s.toUpperCase());

  function element(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  }
  function clear(node) { node.replaceChildren(); }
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
  function createCodeViewer(source, language = "text", filename = "Example output") {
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
    const gutter = element("pre", "code-gutter", Array.from({ length: Math.max(lines, 1) }, (_, i) => i + 1).join("\n"));
    gutter.setAttribute("aria-hidden", "true");
    const pre = element("pre", "code-content");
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
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = typeof body.detail === "object" ? (body.detail.message || JSON.stringify(body.detail)) : body.detail;
      if (response.status === 401 && state.public) expireSession(false);
      else if (response.status === 401 && !$("auth-dialog").open) $("auth-dialog").showModal();
      throw new Error(message || `Request failed (${response.status})`);
    }
    return body;
  }
  function go(section) {
    document.querySelectorAll(".view").forEach((el) => el.classList.toggle("active", el.id === section));
    document.querySelectorAll(".nav-item").forEach((el) => el.classList.toggle("active", el.dataset.section === section));
    $("breadcrumb").textContent = titles[section] || section;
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
  $("cancel-run").addEventListener("click", async () => {
    const job = state.currentJob;
    if (!job) return;
    try { await call("/api/cancel", { method: "POST", headers: { "X-Job-Id": job }, body: "{}" }); }
    catch (err) { showToast(err.message); }
    finally { if (runController) runController.abort(); clearResult(); }
  });
  function populateCatalog() {
    const catalog = state.catalog;
    $("domain-count").textContent = String(new Set(catalog.patterns.map((p) => p.category)).size).padStart(2, "0");
    $("pattern-count").textContent = String(catalog.patterns.length).padStart(2, "0");
    $("pattern-total").textContent = `${catalog.patterns.length} PATTERNS`;
    $("demo-count").textContent = String(catalog.examples.length).padStart(2, "0");
    const quick = $("quick-list"); clear(quick);
    catalog.examples.slice(0, 4).forEach((spec, index) => {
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
    catalog.examples.forEach((e) => examples.append(new Option(`${e.category} — ${e.title}`, e.id)));
    updateExample(); renderPatterns(); renderSdk();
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
      $("mode-badge").textContent = config.live_enabled ? "LIVE ENABLED / OPT-IN" : "OFFLINE FIRST";
      $("connection").textContent = "Backend connected";
      $("quota-left").textContent = config.quotas.remaining;
      populateCatalog();
    } catch (err) { $("connection").textContent = "Connection unavailable"; showToast(err.message); }
  }
  void initialize();
})();
