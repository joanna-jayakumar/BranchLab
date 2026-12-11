/* BranchLab v2 — Progressive-Disclosure Workstation Controller */

const App = {
  meta: null,
  workloads: [],
  activeWorkload: null,
  simState: null,
  breakpoints: new Set(),
  parseErrors: [],
  activeSimPane: "program",
  regMemSub: "regs",
  playTimer: null,

  // Predictors lab state
  labData: null,
  labStepCursor: 0,
  activeLabTab: "transitions",

  // Benchmark state
  lastBenchResult: null,
  benchSortCol: "total_cycles",
  benchSortAsc: true,

  // Security guided state
  lastSecResult: null,
  secStep: 1,

  async init() {
    this.bindModeManager();
    this.bindTopNav();
    this.bindSimulatorControls();
    this.bindDrawerAndPerf();
    this.bindEditor();
    this.bindInspectorAndTrace();
    this.bindPredictorsWorkspace();
    this.bindBenchmarkWorkspace();
    this.bindSecurityWorkspace();
    this.bindReferenceWorkspace();
    this.bindPopoversAndTheme();

    const [metaRes, wlRes] = await Promise.all([
      BranchLabAPI.request("/api/meta"),
      BranchLabAPI.request("/api/workloads"),
    ]);

    if (metaRes.ok) {
      this.meta = metaRes;
      this.populateStrategies(metaRes.strategies);
      this.populateReferenceTables(metaRes.isa, metaRes.strategies);
    }

    if (wlRes.ok) {
      this.workloads = wlRes.workloads;
      this.populateWorkloads(wlRes.workloads);
      const defaultWl = this.workloads.find((w) => w.id === "w08_simple_counting_loop") || this.workloads[0];
      if (defaultWl) {
        document.getElementById("sel-workload").value = defaultWl.id;
        document.getElementById("bench-sel-workload").value = defaultWl.id;
        await this.selectWorkload(defaultWl.id, true);
      }
    }

    this.updateLabContextualControls();
    await this.runPredictorLab(true);
    await this.runSecurityLab();
    await this.refreshExperiments();

    if (window.ExploreApp) {
      ExploreApp.init(this);
    }

    // Restore last selected mode or show initial mode selection screen
    const savedMode = localStorage.getItem("branchlab_mode");
    if (savedMode === "explore" || savedMode === "engineering") {
      this.setMode(savedMode, false);
    } else {
      this.setMode("landing", false);
    }
  },

  /* ==================== Dual-Mode Manager (Preserves Engineering State) ==================== */
  currentMode: "landing",

  bindModeManager() {
    document.getElementById("btn-choose-explore").addEventListener("click", () => this.setMode("explore", true));
    document.getElementById("btn-choose-engineering").addEventListener("click", () => this.setMode("engineering", true));
    document.getElementById("btn-explore-to-eng").addEventListener("click", () => this.setMode("engineering", true));
    document.getElementById("btn-eng-to-explore").addEventListener("click", () => this.setMode("explore", true));
    document.getElementById("btn-explore-mode-menu").addEventListener("click", () => this.setMode("landing", false));
    document.getElementById("btn-eng-mode-menu").addEventListener("click", () => this.setMode("landing", false));
    document.getElementById("btn-dismiss-replay").addEventListener("click", () => {
      document.getElementById("eng-replay-banner").classList.remove("visible");
    });
  },

  setMode(mode, persist = true) {
    this.currentMode = mode;
    if (persist && (mode === "explore" || mode === "engineering")) {
      localStorage.setItem("branchlab_mode", mode);
    }
    document.getElementById("mode-landing").classList.toggle("mode-hidden", mode !== "landing");
    document.getElementById("explore-shell").classList.toggle("mode-hidden", mode !== "explore");
    document.getElementById("engineering-shell").classList.toggle("mode-hidden", mode !== "engineering");

    if (mode === "explore" && window.ExploreApp) {
      ExploreApp.onModeVisible();
    } else if (mode === "engineering") {
      // Redraw any active Engineering charts without altering simulation state
      if (this.lastBenchResult) this.renderBenchmarkChart();
      if (this.lastSecResult && this.secStep === 4) this.renderSecurityStep();
    }
  },

  async inspectInEngineeringMode(opts = {}) {
    this.setMode("engineering", true);
    const banner = document.getElementById("eng-replay-banner");
    const bannerText = document.getElementById("eng-replay-text");

    if (opts.workspace === "predictors") {
      this.switchWorkspace("predictors");
      if (opts.strategy) {
        document.getElementById("lab-sel-strategy").value = opts.strategy;
        this.updateLabContextualControls();
      }
      if (opts.sequence) {
        document.getElementById("inp-lab-seq").value = opts.sequence;
      }
      await this.runPredictorLab(true);
      bannerText.textContent = `Reproducible replay from Explore Mode: Predictors Lab (${opts.strategy || "two_bit"}, sequence "${opts.sequence || "TTTTNTTTTN"}").`;
      banner.classList.add("visible");
      return;
    }

    if (opts.workspace === "benchmark") {
      this.switchWorkspace("benchmark");
      if (opts.workloadId) {
        document.getElementById("bench-sel-workload").value = opts.workloadId;
      }
      await this.runBenchmark();
      bannerText.textContent = `Reproducible replay from Explore Mode: Benchmarking (${opts.label || "Counting Loop"}).`;
      banner.classList.add("visible");
      return;
    }

    if (opts.workspace === "security") {
      this.switchWorkspace("security");
      if (opts.accessIndex !== undefined) document.getElementById("sec-access-idx").value = opts.accessIndex;
      if (opts.secretVal !== undefined) document.getElementById("sec-secret-val").value = opts.secretVal;
      if (opts.mitigation) document.getElementById("sec-mitigation").value = opts.mitigation;
      this.secStep = opts.step || 4;
      await this.runSecurityLab();
      bannerText.textContent = `Reproducible replay from Explore Mode: Conceptual Security Lab (${opts.mitigation || "none"}).`;
      banner.classList.add("visible");
      return;
    }

    // Default: Simulator workspace replay
    this.switchWorkspace("simulator");
    if (opts.strategy) {
      document.getElementById("sel-strategy").value = opts.strategy;
    }
    if (opts.workloadId) {
      document.getElementById("sel-workload").value = opts.workloadId;
      await this.selectWorkload(opts.workloadId, false);
    } else if (opts.source) {
      this.activeWorkload = null;
      this.setEditorSource(opts.source);
    }
    await this.assembleAndLoad();
    if (opts.runToCompletion) {
      await this.runAll(false);
    }
    if (opts.jumpCycle !== undefined && opts.jumpCycle > 0) {
      await this.jumpToCycle(opts.jumpCycle);
    }
    if (opts.pane) {
      this.switchSimPane(opts.pane);
    }
    bannerText.textContent = `Reproducible replay from Explore Mode: ${opts.label || "Experiment"} (identical assembly & CPU config).`;
    banner.classList.add("visible");
  },

  /* ==================== Top Horizontal Navigation ==================== */
  bindTopNav() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => this.switchWorkspace(btn.getAttribute("data-ws")));
    });
  },

  switchWorkspace(ws) {
    document.querySelectorAll(".nav-tab").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-ws") === ws);
    });
    document.querySelectorAll(".workspace").forEach((v) => {
      v.classList.toggle("active", v.id === `ws-${ws}`);
    });
    // Re-render charts cleanly when workspace becomes visible (preserves all state)
    if (ws === "benchmark" && this.lastBenchResult) {
      this.renderBenchmarkChart();
    }
    if (ws === "security" && this.lastSecResult) {
      this.renderSecurityStep();
    }
    if (ws === "predictors") {
      this.renderLabTabContent();
    }
    if (ws === "reference") {
      this.refreshExperiments();
    }
  },

  setStatusPill(text, tone = "") {
    const el = document.getElementById("sim-status-pill");
    if (!el) return;
    el.textContent = text;
    el.className = `status-pill ${tone}`.trim();
  },

  /* ==================== Simulator Controls & Config ==================== */
  getConfigFromUI() {
    let initRegs = this.activeWorkload ? { ...(this.activeWorkload.initial_registers || {}) } : {};
    let initMem = this.activeWorkload ? { ...(this.activeWorkload.initial_memory || {}) } : {};
    const rawRegs = document.getElementById("cfg-init-regs").value.trim();
    const rawMem = document.getElementById("cfg-init-mem").value.trim();
    if (rawRegs) {
      try { initRegs = JSON.parse(rawRegs); } catch (_) { /* validated on server if invalid */ }
    }
    if (rawMem) {
      try { initMem = JSON.parse(rawMem); } catch (_) { /* ignore */ }
    }

    return {
      branch_strategy: document.getElementById("sel-strategy").value,
      branch_resolution_stage: document.getElementById("sel-resolve").value,
      forwarding_enabled: document.getElementById("chk-forwarding").checked,
      memory_architecture: document.getElementById("sel-mem-arch").value,
      bht_size: Number(document.getElementById("cfg-bht-size").value),
      btb_size: Number(document.getElementById("cfg-btb-size").value),
      btb_replacement: document.getElementById("cfg-btb-policy").value,
      ideal_btb: document.getElementById("cfg-ideal-btb").checked,
      ghr_width: Number(document.getElementById("cfg-ghr-width").value),
      lht_size: Number(document.getElementById("cfg-bht-size").value),
      local_history_width: Math.min(8, Number(document.getElementById("cfg-ghr-width").value)),
      max_cycles: Number(document.getElementById("cfg-max-cycles").value) || 5000,
      max_retired: Number(document.getElementById("cfg-max-retired").value) || 2000,
      initial_registers: initRegs,
      initial_memory: initMem,
    };
  },

  markConfigDirty(dirty) {
    const el = document.getElementById("config-dirty-banner");
    if (el) el.classList.toggle("visible", dirty);
  },

  bindSimulatorControls() {
    document.getElementById("sel-workload").addEventListener("change", (e) => {
      this.selectWorkload(e.target.value, true);
    });

    document.getElementById("sel-strategy").addEventListener("change", () => {
      if (!this.simState || this.simState.cycle === 0) {
        this.assembleAndLoad();
      } else {
        this.markConfigDirty(true);
      }
    });

    const dirtyIds = [
      "sel-resolve", "sel-mem-arch", "chk-forwarding", "cfg-bht-size",
      "cfg-btb-size", "cfg-btb-policy", "cfg-ghr-width", "cfg-ideal-btb",
      "cfg-max-cycles", "cfg-max-retired", "cfg-init-regs", "cfg-init-mem",
    ];
    dirtyIds.forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("change", () => this.markConfigDirty(true));
    });

    document.getElementById("btn-run-toggle").addEventListener("click", () => {
      if (this.playTimer) this.stopPlay();
      else this.startPlay();
    });
    document.getElementById("btn-step-fwd").addEventListener("click", () => this.stepForward());
    document.getElementById("btn-reset").addEventListener("click", () => this.resetSim());
    document.getElementById("btn-apply-dirty").addEventListener("click", () => this.assembleAndLoad());

    // Subtabs & Split View
    document.querySelectorAll("#sim-subtabs .subtab").forEach((btn) => {
      btn.addEventListener("click", () => this.switchSimPane(btn.getAttribute("data-pane")));
    });

    document.getElementById("chk-split-view").addEventListener("change", (e) => {
      const cont = document.getElementById("sim-panes-container");
      cont.classList.toggle("split-active", e.target.checked);
      if (e.target.checked && this.activeSimPane === "program") {
        this.switchSimPane("timing");
      }
    });
  },

  switchSimPane(pane) {
    this.activeSimPane = pane;
    document.querySelectorAll("#sim-subtabs .subtab").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-pane") === pane);
    });
    document.querySelectorAll(".sim-pane").forEach((p) => {
      p.classList.toggle("active", p.id === `pane-${pane}`);
    });
  },

  bindDrawerAndPerf() {
    const openDrawer = () => {
      document.getElementById("drawer-backdrop").classList.add("open");
      document.getElementById("settings-drawer").classList.add("open");
    };
    const closeDrawer = () => {
      document.getElementById("drawer-backdrop").classList.remove("open");
      document.getElementById("settings-drawer").classList.remove("open");
    };

    document.getElementById("btn-open-drawer").addEventListener("click", openDrawer);
    document.getElementById("btn-close-drawer").addEventListener("click", closeDrawer);
    document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);

    document.getElementById("btn-step-back").addEventListener("click", () => this.stepBackward());
    document.getElementById("btn-run-complete").addEventListener("click", () => {
      closeDrawer();
      this.runAll(false);
    });
    document.getElementById("btn-run-bp").addEventListener("click", () => {
      closeDrawer();
      this.runAll(true);
    });
    document.getElementById("btn-verify-oracle").addEventListener("click", () => {
      closeDrawer();
      this.verifyOracle();
    });
    document.getElementById("btn-jump-cycle").addEventListener("click", () => {
      const c = Number(document.getElementById("inp-jump-cycle").value || 0);
      this.jumpToCycle(c);
    });
    document.getElementById("btn-drawer-apply").addEventListener("click", async () => {
      await this.assembleAndLoad();
      closeDrawer();
    });

    // Performance Details Drawer
    const perfDrawer = document.getElementById("perf-drawer");
    const perfBtn = document.getElementById("btn-toggle-perf");
    const togglePerf = (force) => {
      const open = force !== undefined ? force : !perfDrawer.classList.contains("open");
      perfDrawer.classList.toggle("open", open);
      perfBtn.textContent = open ? "Performance Details ▾" : "Performance Details ▴";
    };
    perfBtn.addEventListener("click", () => togglePerf());
    document.getElementById("btn-close-perf").addEventListener("click", () => togglePerf(false));
    document.getElementById("btn-perf-save").addEventListener("click", () => this.saveSimulation());
    document.getElementById("btn-perf-pdf").addEventListener("click", () => this.downloadPdf());
  },

  populateStrategies(strategies) {
    const simSel = document.getElementById("sel-strategy");
    const labSel = document.getElementById("lab-sel-strategy");
    const baseSel = document.getElementById("sel-bench-baseline");
    const checks = document.getElementById("bench-strategy-checks");

    simSel.innerHTML = "";
    labSel.innerHTML = "";
    baseSel.innerHTML = "";
    checks.innerHTML = "";

    strategies.forEach((s) => {
      simSel.insertAdjacentHTML("beforeend", `<option value="${s.id}" ${s.id === "two_bit" ? "selected" : ""}>${this._esc(s.name)}</option>`);
      if (s.id !== "stall_until_resolution") {
        labSel.insertAdjacentHTML("beforeend", `<option value="${s.id}" ${s.id === "two_bit" ? "selected" : ""}>${this._esc(s.name)}</option>`);
      }
      baseSel.insertAdjacentHTML("beforeend", `<option value="${s.id}" ${s.id === "stall_until_resolution" ? "selected" : ""}>${this._esc(s.name)}</option>`);
      checks.insertAdjacentHTML(
        "beforeend",
        `<label class="field-inline"><input type="checkbox" class="bench-strat-chk" value="${s.id}" checked> ${this._esc(s.name)}</label>`
      );
    });

    checks.querySelectorAll(".bench-strat-chk").forEach((chk) => {
      chk.addEventListener("change", () => this.updateBenchStratCount());
    });
    this.updateBenchStratCount();
  },

  populateWorkloads(workloads) {
    const simSel = document.getElementById("sel-workload");
    const benchSel = document.getElementById("bench-sel-workload");
    simSel.innerHTML = "";
    benchSel.innerHTML = "";
    workloads.forEach((w) => {
      const opt = `<option value="${w.id}">${this._esc(w.title)}</option>`;
      simSel.insertAdjacentHTML("beforeend", opt);
      benchSel.insertAdjacentHTML("beforeend", opt);
    });
  },

  populateReferenceTables(isa, strategies) {
    const isaBody = document.querySelector("#tbl-ref-isa tbody");
    isaBody.innerHTML = isa.map((i) =>
      `<tr><td class="mono"><strong>${i.mnemonic}</strong></td><td>${this._esc(i.category)}</td><td class="mono">${this._esc(i.syntax)}</td><td class="wrap">${this._esc(i.description)}</td></tr>`
    ).join("");

    const strBody = document.querySelector("#tbl-ref-strategies tbody");
    strBody.innerHTML = strategies.map((s) =>
      `<tr><td><strong>${this._esc(s.name)}</strong></td><td>${this._esc(s.category)}</td><td class="wrap">${this._esc(s.description)}</td></tr>`
    ).join("");
  },

  async selectWorkload(wid, autoAssemble = false) {
    const wl = this.workloads.find((w) => w.id === wid);
    if (!wl) return;
    this.activeWorkload = wl;
    this.breakpoints.clear();
    this.setEditorSource(wl.source);
    this.renderWorkloadInfo(wl);
    if (autoAssemble) {
      await this.assembleAndLoad();
    }
  },

  renderWorkloadInfo(wl) {
    const el = document.getElementById("workload-info-drawer");
    if (!el || !wl) return;
    const expRegs = Object.entries(wl.expected_registers || {}).map(([k, v]) => `${k}=${v}`).join(", ") || "—";
    el.innerHTML = `
      <div><strong>${this._esc(wl.title)}</strong> (${this._esc(wl.category)}) — ${this._esc(wl.description)}</div>
      <div class="mono text-muted" style="margin-top:4px;">Expected Registers: ${this._esc(expRegs)} | Branch Behaviour: ${this._esc(wl.expected_branch_behaviour)}</div>`;
  },

  /* ==================== Assembly Editor ==================== */
  bindEditor() {
    const ta = document.getElementById("sim-editor-text");
    const gutter = document.getElementById("sim-editor-gutter");
    ta.addEventListener("input", () => this.renderGutter());
    ta.addEventListener("scroll", () => { gutter.scrollTop = ta.scrollTop; });

    document.getElementById("btn-assemble").addEventListener("click", () => this.assembleAndLoad());
    document.getElementById("btn-validate").addEventListener("click", () => this.validateSource());
    document.getElementById("btn-reset-wl").addEventListener("click", () => {
      if (this.activeWorkload) this.setEditorSource(this.activeWorkload.source);
    });
    document.getElementById("btn-toggle-wl-info").addEventListener("click", () => {
      const box = document.getElementById("workload-info-drawer");
      box.style.display = box.style.display === "none" ? "block" : "none";
    });

    const fileInput = document.getElementById("hidden-file-input");
    document.getElementById("btn-import-asm").addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", (ev) => {
      const file = ev.target.files && ev.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        this.activeWorkload = null;
        this.setEditorSource(String(reader.result || ""));
        this.setStatusPill(`IMPORTED ${file.name}`);
      };
      reader.readAsText(file);
      fileInput.value = "";
    });

    document.getElementById("btn-export-asm").addEventListener("click", () => {
      const blob = new Blob([this.getEditorSource()], { type: "text/plain" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "branchlab_program.asm";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    });
  },

  setEditorSource(text) {
    document.getElementById("sim-editor-text").value = text;
    this.parseErrors = [];
    this.renderParseErrors([]);
    this.renderGutter();
  },

  getEditorSource() {
    return document.getElementById("sim-editor-text").value;
  },

  renderGutter() {
    const lines = this.getEditorSource().split("\n");
    const errSet = new Set(this.parseErrors.map((e) => e.line));
    let activeLine = null;
    if (this.simState && this.simState.pipeline_stages && this.simState.pipeline_stages.IF && this.simState.pipeline_stages.IF.instruction) {
      activeLine = this.simState.pipeline_stages.IF.instruction.source_line;
    }
    const gutter = document.getElementById("sim-editor-gutter");
    let html = "";
    for (let i = 1; i <= lines.length; i++) {
      const cls = [
        "gutter-line",
        this.breakpoints.has(i) ? "has-bp" : "",
        activeLine === i ? "active-pc" : "",
        errSet.has(i) ? "error-line" : "",
      ].filter(Boolean).join(" ");
      html += `<div class="${cls}" data-line="${i}" title="Toggle breakpoint on line ${i}"><span class="bp-dot"></span><span>${i}</span></div>`;
    }
    gutter.innerHTML = html;
    gutter.querySelectorAll(".gutter-line").forEach((el) => {
      el.addEventListener("click", () => this.toggleBreakpoint(Number(el.getAttribute("data-line"))));
    });
  },

  async toggleBreakpoint(line) {
    if (this.breakpoints.has(line)) this.breakpoints.delete(line);
    else this.breakpoints.add(line);
    this.renderGutter();
    await BranchLabAPI.request("/api/sim/breakpoints", "POST", { breakpoints: Array.from(this.breakpoints) });
  },

  renderParseErrors(errors) {
    this.parseErrors = errors || [];
    const box = document.getElementById("sim-error-box");
    if (!errors || errors.length === 0) {
      box.classList.remove("visible");
      box.innerHTML = "";
    } else {
      box.classList.add("visible");
      box.innerHTML = errors.map((e) => `<div>Line ${e.line}: ${this._esc(e.message)}</div>`).join("");
    }
    this.renderGutter();
  },

  /* ==================== Simulator API Actions ==================== */
  async validateSource() {
    const res = await BranchLabAPI.request("/api/sim/validate", "POST", { source: this.getEditorSource() });
    if (res.ok) {
      this.renderParseErrors([]);
      this.setStatusPill(`VALID (${res.instruction_count} instrs)`, "ok");
    } else {
      this.renderParseErrors(res.errors || [{ line: 1, message: res.error || "Parse error" }]);
      this.setStatusPill("SYNTAX ERROR", "err");
    }
  },

  async assembleAndLoad() {
    this.stopPlay();
    const res = await BranchLabAPI.request("/api/sim/load", "POST", {
      source: this.getEditorSource(),
      config: this.getConfigFromUI(),
      breakpoints: Array.from(this.breakpoints),
    });
    if (!res.ok) {
      const errs = (res.parse && res.parse.errors) || [{ line: 1, message: res.error || "Load failed" }];
      this.renderParseErrors(errs);
      this.setStatusPill("ASSEMBLE ERROR", "err");
      this.switchSimPane("program");
      return false;
    }
    this.renderParseErrors([]);
    this.markConfigDirty(false);
    document.getElementById("sb-oracle").textContent = "—";
    document.getElementById("sb-oracle").className = "";
    this.applySimState(res.state);
    this.setStatusPill("READY", "");
    return true;
  },

  async stepForward() {
    const res = await BranchLabAPI.request("/api/sim/step", "POST");
    if (res.ok) {
      this.applySimState(res.state);
      if (res.state.halted) this.setStatusPill(`HALTED (${res.state.termination_reason})`, "ok");
      else this.setStatusPill("PAUSED", "");
    }
  },

  async stepBackward() {
    this.stopPlay();
    const res = await BranchLabAPI.request("/api/sim/step-back", "POST");
    if (res.ok) {
      this.applySimState(res.state);
      this.setStatusPill(`HISTORY C${res.state.cycle}`, "warn");
    }
  },

  async jumpToCycle(cycle) {
    this.stopPlay();
    const res = await BranchLabAPI.request("/api/sim/jump", "POST", { cycle });
    if (res.ok) {
      this.applySimState(res.state);
      this.setStatusPill(res.state.is_historical ? `HISTORY C${res.state.cycle}` : "READY", res.state.is_historical ? "warn" : "");
    }
  },

  async runAll(stopAtBreakpoint = true) {
    this.stopPlay();
    const res = await BranchLabAPI.request("/api/sim/run", "POST", { stop_at_breakpoint: stopAtBreakpoint });
    if (res.ok) {
      this.applySimState(res.state);
      if (res.state.hit_breakpoint) {
        this.setStatusPill(`BREAKPOINT L${res.state.hit_breakpoint}`, "warn");
      } else {
        this.setStatusPill(`COMPLETED (${res.state.termination_reason})`, "ok");
      }
    }
  },

  async resetSim() {
    this.stopPlay();
    const res = await BranchLabAPI.request("/api/sim/reset", "POST");
    if (res.ok) {
      this.applySimState(res.state);
      document.getElementById("sb-oracle").textContent = "—";
      this.setStatusPill("READY", "");
    }
  },

  startPlay() {
    if (this.playTimer) return;
    const btn = document.getElementById("btn-run-toggle");
    btn.textContent = "Pause";
    this.setStatusPill("RUNNING", "accent");
    const ms = Number(document.getElementById("sel-speed").value) || 300;
    this.playTimer = setInterval(async () => {
      if (this.simState && this.simState.halted && !this.simState.is_historical) {
        this.stopPlay();
        return;
      }
      await this.stepForward();
      if (this.simState && this.simState.halted && !this.simState.is_historical) {
        this.stopPlay();
      }
    }, ms);
  },

  stopPlay() {
    if (this.playTimer) {
      clearInterval(this.playTimer);
      this.playTimer = null;
    }
    const btn = document.getElementById("btn-run-toggle");
    if (btn) btn.textContent = "Run";
    if (this.simState && !this.simState.halted && this.simState.cycle > 0) {
      this.setStatusPill("PAUSED", "");
    }
  },

  async verifyOracle() {
    const res = await BranchLabAPI.request("/api/sim/verify", "POST");
    if (res.ok) {
      const v = res.verification;
      const el = document.getElementById("sb-oracle");
      el.textContent = v.equivalent ? "PASS" : "MISMATCH";
      el.className = v.equivalent ? "text-ok" : "text-err";
      const st = await BranchLabAPI.request("/api/sim/state");
      if (st.ok) this.applySimState(st.state);
      this.setStatusPill(v.equivalent ? "ORACLE PASS" : "ORACLE MISMATCH", v.equivalent ? "ok" : "err");
    }
  },

  /* ==================== Render Simulator State ==================== */
  applySimState(state) {
    this.simState = state;
    if (!state || !state.loaded) return;

    const m = state.metrics || {};
    document.getElementById("sim-cycle-pill").textContent = `Cycle ${state.cycle}${state.is_historical ? ` / ${state.max_recorded_cycle}` : ""}`;
    document.getElementById("inp-jump-cycle").value = state.cycle;
    document.getElementById("strip-pc").textContent = state.pc_hex;
    document.getElementById("strip-resolve").textContent = state.config.branch_resolution_stage;

    // Compact bottom status bar
    document.getElementById("sb-cycles").textContent = m.total_cycles ?? 0;
    document.getElementById("sb-retired").textContent = m.retired_instructions ?? 0;
    document.getElementById("sb-cpi").textContent = m.cpi !== null && m.cpi !== undefined ? m.cpi : "N/A";
    document.getElementById("sb-acc").textContent = m.direction_accuracy_pct !== null && m.direction_accuracy_pct !== undefined ? `${m.direction_accuracy_pct}%` : "N/A";

    this.renderLivePipelineStrip(state);
    this.renderPerformanceDetails(m);
    this.renderGutter();
    this.renderInspector();
    this.renderTrace();
    this.renderHazardsTab();

    DatapathView.render(document.getElementById("cpu-datapath-svg"), state, (info) => {
      document.getElementById("datapath-inspect-label").textContent = info;
    });

    TimingView.render(
      document.getElementById("timing-table"),
      state.timing,
      document.getElementById("inp-timing-filter").value,
      state.cycle,
      (cyc) => this.jumpToCycle(cyc)
    );
  },

  renderLivePipelineStrip(state) {
    const stages = state.pipeline_stages || {};
    const names = ["IF", "ID", "EX", "MEM", "WB"];
    names.forEach((s) => {
      const info = stages[s] || { state: "idle" };
      const card = document.getElementById(`stage-card-${s}`);
      const tag = document.getElementById(`stage-tag-${s}`);
      const ins = document.getElementById(`stage-instr-${s}`);
      const meta = document.getElementById(`stage-meta-${s}`);

      card.className = "stage-card";
      if (info.state === "stalled") card.classList.add("state-stalled");
      if (info.state === "flushed") card.classList.add("state-flushed");

      const tagText = (info.state || "idle").toUpperCase();
      tag.textContent = tagText;
      tag.className = `stage-tag ${info.state || ""}`.trim();

      if (info.instruction) {
        ins.textContent = info.instruction.asm;
        meta.textContent = `#${info.instruction.dynamic_id} @ ${info.instruction.address_hex}`;
      } else {
        ins.textContent = info.state === "bubble" ? "BUBBLE" : info.state === "stalled" ? "STALL" : info.state === "flushed" ? "FLUSH" : "IDLE";
        meta.textContent = info.reason || (s === "IF" ? `PC: ${state.pc_hex}` : "—");
      }
    });

    const runBadge = document.getElementById("strip-run-state");
    if (runBadge) {
      if (state.halted) {
        runBadge.textContent = "COMPLETED";
        runBadge.className = "status-pill ok";
      } else if (state.cycle > 0) {
        runBadge.textContent = state.is_historical ? "HISTORICAL" : "ACTIVE";
        runBadge.className = `status-pill ${state.is_historical ? "warn" : "accent"}`;
      } else {
        runBadge.textContent = "READY";
        runBadge.className = "status-pill";
      }
    }

    const sigEl = document.getElementById("strip-active-signals");
    const notes = [];
    (state.forwarding_events || []).forEach((f) => {
      notes.push(`Forward: ${f.source_stage} → ${f.target_stage}.${f.operand} (${f.register}=${f.value_hex})`);
    });
    (state.hazards_this_cycle || []).forEach((h) => {
      notes.push(`${h.category.toUpperCase()} (${h.stage}): ${h.description}`);
    });
    if (notes.length > 0) {
      sigEl.textContent = notes.join("  |  ");
      sigEl.className = state.control_signals && state.control_signals.flush ? "text-err" : "text-warn";
    } else {
      sigEl.textContent = "No active hazards or forwarding in current cycle.";
      sigEl.className = "text-muted";
    }
  },

  renderPerformanceDetails(m) {
    const el = document.getElementById("perf-details-grid");
    if (!el) return;
    const fmt = (v, suf = "") => (v === null || v === undefined ? "N/A" : `${v}${suf}`);
    const metrics = [
      ["Total Cycles", m.total_cycles ?? 0],
      ["Fetched / Decoded / Exec", `${m.fetched_instructions ?? 0} / ${m.decoded_instructions ?? 0} / ${m.executed_instructions ?? 0}`],
      ["Retired / Squashed", `${m.retired_instructions ?? 0} / ${m.squashed_instructions ?? 0}`],
      ["CPI / IPC", `${fmt(m.cpi)} / ${fmt(m.ipc)}`],
      ["Pipeline Utilization", fmt(m.pipeline_utilization_pct, "%")],
      ["Cond. Branches (T / NT)", `${m.conditional_branches ?? 0} (${m.taken_branches ?? 0} / ${m.not_taken_branches ?? 0})`],
      ["Unconditional Jumps", m.unconditional_branches ?? 0],
      ["Direction Accuracy", fmt(m.direction_accuracy_pct, "%")],
      ["Next-PC Accuracy", fmt(m.next_pc_accuracy_pct, "%")],
      ["Misprediction Rate", fmt(m.misprediction_rate_pct, "%")],
      ["Control / Data / Struct Stalls", `${m.control_stall_cycles ?? 0} / ${m.data_stall_cycles ?? 0} / ${m.structural_stall_cycles ?? 0}`],
      ["Unique Stalled Cycles", m.total_unique_stalled_cycles ?? 0],
      ["Flushed Instructions", m.flushed_instructions ?? 0],
      ["Avg Recovery Penalty", fmt(m.avg_branch_recovery_penalty, " cyc")],
      ["Forwarding Events", m.forwarding_events ?? 0],
      ["BTB Hits / Misses", `${m.btb_hits ?? 0} / ${m.btb_misses ?? 0}`],
      ["BHT Aliasing Events", m.bht_aliasing_events ?? 0],
      ["Predictor + BTB Storage", `${m.total_predictor_bits ?? 0} bits`],
      ["Python Runtime (Host)", `${m.python_runtime_ms ?? 0} ms`],
    ];
    el.innerHTML = metrics.map(([l, v]) => `<div class="summary-cell"><div class="lbl">${l}</div><div class="val" style="font-size:13.5px;">${v}</div></div>`).join("");
  },

  /* ==================== Inspector, Timing, Trace & Hazards ==================== */
  bindInspectorAndTrace() {
    document.querySelectorAll("#regmem-subtabs button").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.regMemSub = btn.getAttribute("data-sub");
        document.querySelectorAll("#regmem-subtabs button").forEach((b) => {
          b.classList.toggle("btn-primary", b === btn);
        });
        document.getElementById("lbl-nonzero-regs").style.display = this.regMemSub === "regs" ? "inline-flex" : "none";
        this.renderInspector();
      });
    });
    document.getElementById("chk-nonzero-regs").addEventListener("change", () => this.renderInspector());

    document.getElementById("inp-timing-filter").addEventListener("input", () => {
      if (this.simState) {
        TimingView.render(
          document.getElementById("timing-table"),
          this.simState.timing,
          document.getElementById("inp-timing-filter").value,
          this.simState.cycle,
          (cyc) => this.jumpToCycle(cyc)
        );
      }
    });
    document.getElementById("btn-timing-zoom-in").addEventListener("click", () => {
      TimingView.cellWidth = Math.min(64, TimingView.cellWidth + 6);
      if (this.simState) this.applySimState(this.simState);
    });
    document.getElementById("btn-timing-zoom-out").addEventListener("click", () => {
      TimingView.cellWidth = Math.max(24, TimingView.cellWidth - 6);
      if (this.simState) this.applySimState(this.simState);
    });

    document.getElementById("sel-trace-filter").addEventListener("change", () => this.renderTrace());
    document.getElementById("inp-trace-search").addEventListener("input", () => this.renderTrace());
    document.getElementById("btn-trace-csv").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/csv", { kind: "trace" }, "branchlab_trace.csv").catch((e) => this.setStatusPill(e.message, "err"));
    });
    document.getElementById("btn-trace-json").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/json", { kind: "simulation" }, "branchlab_simulation.json").catch((e) => this.setStatusPill(e.message, "err"));
    });
  },

  renderInspector() {
    const el = document.getElementById("inspector-body");
    if (!el || !this.simState) return;

    if (this.regMemSub === "regs") {
      const onlyNonZero = document.getElementById("chk-nonzero-regs").checked;
      const regs = (this.simState.registers || []).filter((r) => !onlyNonZero || r.unsigned !== 0 || r.changed);
      el.innerHTML = `<table class="tech-table mono"><thead><tr><th>Reg</th><th>Signed</th><th>Unsigned</th><th>Hexadecimal</th><th>Binary (32-bit)</th></tr></thead><tbody>` +
        regs.map((r) => `<tr class="${r.changed ? "changed-row" : ""}"><td><strong>${r.name}</strong></td><td>${r.signed}</td><td>${r.unsigned}</td><td>${r.hex}</td><td>${r.binary}</td></tr>`).join("") +
        `</tbody></table>`;
    } else if (this.regMemSub === "pipe") {
      const pr = this.simState.pipeline_registers || {};
      el.innerHTML = `<table class="tech-table mono"><thead><tr><th>Pipeline Reg</th><th>Valid</th><th>Instruction / Bubble</th><th>Data / Signals</th></tr></thead><tbody>` +
        ["IF/ID", "ID/EX", "EX/MEM", "MEM/WB"].map((name) => {
          const p = pr[name] || {};
          const ins = p.instruction ? `#${p.instruction.dynamic_id} ${p.instruction.asm}` : (p.bubble_reason ? `BUBBLE (${p.bubble_reason})` : "EMPTY");
          let det = "—";
          if (name === "ID/EX" && p.valid) det = `rs1=${p.rs1_hex} rs2=${p.rs2_hex} imm=${p.imm}`;
          else if (name === "EX/MEM" && p.valid) det = `alu=${p.alu_hex} taken=${p.branch_taken}`;
          else if (name === "MEM/WB" && p.valid) det = `write_val=${p.write_hex}`;
          else if (name === "IF/ID" && p.valid) det = `fetched_npc=${p.fetched_next_pc || "—"}`;
          return `<tr><td><strong>${name}</strong></td><td>${p.valid ? "1" : "0"}</td><td>${this._esc(ins)}</td><td class="wrap">${this._esc(det)}</td></tr>`;
        }).join("") + `</tbody></table>`;
    } else if (this.regMemSub === "mem") {
      el.innerHTML = `<table class="tech-table mono"><thead><tr><th>Address</th><th>Signed</th><th>Unsigned</th><th>Hex</th><th>Little-Endian Bytes</th></tr></thead><tbody>` +
        (this.simState.memory || []).map((m) => `<tr class="${m.changed ? "changed-row" : ""}"><td>${m.address_hex}</td><td>${m.signed}</td><td>${m.unsigned}</td><td>${m.hex}</td><td>${m.bytes_le}</td></tr>`).join("") +
        `</tbody></table>`;
    } else {
      const alu = this.simState.alu_info || {};
      const ctrl = this.simState.control_signals || {};
      el.innerHTML = `<div style="padding:14px;" class="mono">
        <div style="margin-bottom:10px;"><strong>ALU Operation:</strong> ${alu.active ? `${alu.opcode} | A=${alu.op_a_hex} | B=${alu.op_b_hex} | Result=${alu.result_hex} | Zero=${alu.zero} | Overflow=${alu.overflow}` : "IDLE"}</div>
        <div style="margin-bottom:6px;"><strong>Active Control Signals:</strong></div>
        <div style="display:flex; flex-wrap:wrap; gap:6px;">
          ${Object.entries(ctrl).map(([k, v]) => `<span class="status-pill ${v ? "accent" : ""}">${k}: ${v ? "1" : "0"}</span>`).join("")}
        </div>
      </div>`;
    }
  },

  renderTrace() {
    const tbody = document.querySelector("#tbl-trace tbody");
    if (!tbody || !this.simState) return;
    const filter = document.getElementById("sel-trace-filter").value;
    const q = (document.getElementById("inp-trace-search").value || "").trim().toLowerCase();
    const events = (this.simState.trace || []).filter((e) => {
      if (filter !== "ALL" && e.event_type !== filter) return false;
      if (!q) return true;
      return `${e.cycle} ${e.address_hex} ${e.instruction_text} ${e.description}`.toLowerCase().includes(q);
    });
    tbody.innerHTML = events.slice(-200).reverse().map((e) => {
      const cls = e.event_type === "FLUSH" || e.event_type === "BRANCH_MISPREDICT" || e.event_type === "ERROR" ? "error-row" : "";
      return `<tr class="${cls}"><td class="mono">${e.cycle}</td><td class="mono">${e.dynamic_id ?? "—"}</td><td class="mono">${e.address_hex}</td><td class="mono">${e.stage}</td><td class="mono">${e.event_type}</td><td class="wrap">${this._esc(e.description)}</td></tr>`;
    }).join("") || `<tr><td colspan="6" class="text-muted">No matching execution events.</td></tr>`;
  },

  renderHazardsTab() {
    if (!this.simState) return;
    const m = this.simState.metrics || {};
    document.getElementById("hazard-summary-inline").textContent =
      `Control: ${m.control_stall_cycles ?? 0} | Data: ${m.data_stall_cycles ?? 0} | Structural: ${m.structural_stall_cycles ?? 0} | Flushes: ${m.flushed_instructions ?? 0} | Forwardings: ${m.forwarding_events ?? 0}`;

    const trace = this.simState.trace || [];
    const hazEvents = trace.filter((e) => e.hazard_category && e.event_type !== "FORWARD");
    document.querySelector("#tbl-hazard-events tbody").innerHTML = hazEvents.slice(-80).reverse().map((e) =>
      `<tr><td class="mono">${e.cycle}</td><td><span class="status-pill warn">${e.hazard_category}</span></td><td class="mono">${e.stage}</td><td class="mono">${this._esc(e.instruction_text)}</td><td class="wrap">${this._esc(e.description)}</td></tr>`
    ).join("") || `<tr><td colspan="5" class="text-muted">No hazards detected in current run.</td></tr>`;

    const fwdEvents = trace.filter((e) => e.event_type === "FORWARD");
    document.querySelector("#tbl-forward-events tbody").innerHTML = fwdEvents.slice(-60).reverse().map((e) =>
      `<tr><td class="mono">${e.cycle}</td><td class="mono">${e.stage}</td><td class="mono">${this._esc(e.instruction_text)}</td><td class="wrap">${this._esc(e.description)}</td></tr>`
    ).join("") || `<tr><td colspan="4" class="text-muted">No forwarding events recorded yet.</td></tr>`;
  },

  /* ==================== 2. PREDICTORS WORKSPACE ==================== */
  bindPredictorsWorkspace() {
    document.getElementById("lab-sel-strategy").addEventListener("change", () => {
      this.updateLabContextualControls();
      this.runPredictorLab(true);
    });
    document.querySelectorAll(".preset-seq").forEach((b) => {
      b.addEventListener("click", () => {
        document.getElementById("inp-lab-seq").value = b.getAttribute("data-seq");
        this.runPredictorLab(true);
      });
    });
    document.getElementById("btn-lab-run").addEventListener("click", () => this.runPredictorLab(true));
    document.getElementById("btn-lab-step").addEventListener("click", async () => {
      if (!this.labData) await this.runPredictorLab(false);
      const item = this._currentLabItem();
      if (!item) return;
      if (this.labStepCursor < item.steps.length) this.labStepCursor++;
      this.renderLabSummaryAndTab();
    });
    document.getElementById("btn-lab-reset").addEventListener("click", () => {
      this.labStepCursor = 0;
      this.renderLabSummaryAndTab();
    });

    document.querySelectorAll("#lab-subtabs .subtab").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.activeLabTab = btn.getAttribute("data-labtab");
        document.querySelectorAll("#lab-subtabs .subtab").forEach((b) => b.classList.toggle("active", b === btn));
        this.renderLabTabContent();
      });
    });
  },

  updateLabContextualControls() {
    const strat = document.getElementById("lab-sel-strategy").value;
    const isDynamic = ["one_bit", "two_bit", "gshare", "local_history", "tournament"].includes(strat);
    const hasGhr = ["gshare", "tournament"].includes(strat);
    const hasLht = ["local_history", "tournament"].includes(strat);
    const isTourn = strat === "tournament";

    document.getElementById("lab-param-init").style.display = isDynamic ? "flex" : "none";
    document.getElementById("lab-param-bht").style.display = isDynamic ? "flex" : "none";
    document.getElementById("lab-param-ghr").style.display = hasGhr ? "flex" : "none";
    document.getElementById("lab-param-lht").style.display = hasLht ? "flex" : "none";

    // Contextual tab visibility
    const showTab = (id, vis) => {
      const btn = document.querySelector(`#lab-subtabs [data-labtab="${id}"]`);
      if (btn) btn.style.display = vis ? "inline-block" : "none";
    };
    showTab("bht", isDynamic);
    showTab("ghr", hasGhr);
    showTab("lht", hasLht);
    showTab("tournament", isTourn);

    // Fallback if active tab was hidden
    const activeBtn = document.querySelector(`#lab-subtabs [data-labtab="${this.activeLabTab}"]`);
    if (activeBtn && activeBtn.style.display === "none") {
      this.activeLabTab = "transitions";
      document.querySelectorAll("#lab-subtabs .subtab").forEach((b) => b.classList.toggle("active", b.getAttribute("data-labtab") === "transitions"));
    }
  },

  async runPredictorLab(executeAll = true) {
    const seq = document.getElementById("inp-lab-seq").value;
    const res = await BranchLabAPI.request("/api/predictor-lab/run", "POST", {
      sequence: seq,
      initial_state: Number(document.getElementById("sel-lab-init").value),
      bht_size: Number(document.getElementById("sel-lab-bht").value),
      ghr_width: Number(document.getElementById("sel-lab-ghr").value),
      local_history_width: Number(document.getElementById("sel-lab-lht").value),
    });
    if (!res.ok) return;
    this.labData = res;
    const item = this._currentLabItem();
    this.labStepCursor = executeAll && item ? item.steps.length : 0;
    this.renderLabSummaryAndTab();
  },

  _currentLabItem() {
    if (!this.labData) return null;
    const strat = document.getElementById("lab-sel-strategy").value;
    return this.labData.comparisons.find((c) => c.strategy === strat) || this.labData.comparisons[0];
  },

  renderLabSummaryAndTab() {
    const item = this._currentLabItem();
    if (!item) return;
    const visibleSteps = item.steps.slice(0, this.labStepCursor);
    const last = visibleSteps[visibleSteps.length - 1];
    const correctSoFar = visibleSteps.filter((s) => s.correct).length;
    const acc = visibleSteps.length ? `${(correctSoFar / visibleSteps.length * 100).toFixed(1)}%` : "N/A";

    document.getElementById("lab-kpi-step").textContent = `${this.labStepCursor} / ${item.total}`;
    document.getElementById("lab-kpi-pred").textContent = last ? (last.predicted === "T" ? "Taken (T)" : "Not Taken (N)") : "—";
    document.getElementById("lab-kpi-actual").textContent = last ? (last.actual === "T" ? "Taken (T)" : "Not Taken (N)") : "—";
    document.getElementById("lab-kpi-acc").textContent = acc;
    document.getElementById("lab-kpi-bits").textContent = `${item.memory_bits} bits`;
    document.getElementById("lab-active-label").textContent = item.display_name;

    this.renderLabTabContent();
  },

  renderLabTabContent() {
    const el = document.getElementById("lab-tab-content");
    const item = this._currentLabItem();
    if (!el || !item) return;
    const tab = this.activeLabTab;

    if (tab === "transitions") {
      const showTwoBit = ["two_bit", "gshare", "local_history", "tournament"].includes(item.strategy);
      const showOneBit = item.strategy === "one_bit";
      const activeEntry = item.final_state && item.final_state.bht && item.final_state.bht.entries
        ? item.final_state.bht.entries.find((e) => e.accesses > 0) : null;
      let html = "";
      if (showTwoBit) {
        html += `<svg id="svg-fsm-2bit" viewBox="0 0 560 175" style="width:100%; max-width:660px; height:175px; background:var(--bg-app); border:1px solid var(--border); margin-bottom:12px;"></svg>`;
      } else if (showOneBit) {
        html += `<svg id="svg-fsm-1bit" viewBox="0 0 560 155" style="width:100%; max-width:660px; height:155px; background:var(--bg-app); border:1px solid var(--border); margin-bottom:12px;"></svg>`;
      }
      html += `<h4 style="font-size:12px; color:var(--text-secondary); margin-bottom:6px;">All Predictors on Sequence "${this._esc(this.labData.sequence)}" (Storage = Predictor Table Bits Only; BTB accounted separately in CPU Benchmark)</h4>
      <table class="tech-table"><thead><tr><th>Predictor</th><th>Correct</th><th>Mispredictions</th><th>Accuracy</th><th>Predictor Bits</th></tr></thead><tbody>` +
        this.labData.comparisons.map((c) =>
          `<tr class="${c.strategy === item.strategy ? "changed-row" : ""}"><td><strong>${this._esc(c.display_name)}</strong></td><td class="mono text-ok">${c.correct}</td><td class="mono text-err">${c.mispredictions}</td><td class="mono"><strong>${c.accuracy_pct}%</strong></td><td class="mono">${c.memory_bits} bits</td></tr>`
        ).join("") + `</tbody></table>`;
      el.innerHTML = html;
      if (showTwoBit) MicroCharts.renderTwoBitFSM(document.getElementById("svg-fsm-2bit"), activeEntry ? activeEntry.counter : 1);
      if (showOneBit) MicroCharts.renderOneBitFSM(document.getElementById("svg-fsm-1bit"), activeEntry ? activeEntry.counter : 0);
    } else if (tab === "trace") {
      const steps = item.steps.slice(0, this.labStepCursor);
      el.innerHTML = `<table class="tech-table mono"><thead><tr><th>Step</th><th>Index</th><th>State Before</th><th>Predicted</th><th>Actual</th><th>Result</th><th>State After</th></tr></thead><tbody>` +
        (steps.map((s) => `<tr class="${s.correct ? "" : "error-row"}"><td>${s.step}</td><td>${s.index ?? "—"}</td><td>${this._esc(s.state_before)}</td><td>${s.predicted}</td><td>${s.actual}</td><td><span class="status-pill ${s.correct ? "ok" : "err"}">${s.correct ? "HIT" : "MISS"}</span></td><td>${this._esc(s.state_after)}</td></tr>`).join("") ||
        `<tr><td colspan="7" class="text-muted">Click Execute All or Step to observe prediction transitions.</td></tr>`) + `</tbody></table>`;
    } else if (tab === "bht") {
      const bht = (item.final_state && item.final_state.bht) || (this.simState && this.simState.predictor_state && this.simState.predictor_state.bht);
      if (!bht || !bht.entries) {
        el.innerHTML = `<p class="text-muted">No BHT entries for this predictor.</p>`;
        return;
      }
      el.innerHTML = `<div class="mono text-muted" style="margin-bottom:8px;">BHT Size: ${bht.size} | Counter Width: ${bht.bits}-bit | Aliasing Events: ${bht.total_aliasing_events}</div>
      <table class="tech-table mono"><thead><tr><th>Index</th><th>Last PC</th><th>State</th><th>Prediction</th><th>Last Actual</th><th>Accesses</th><th>Aliased</th></tr></thead><tbody>` +
        bht.entries.map((e) => `<tr class="${e.aliased ? "error-row" : e.accesses > 0 ? "changed-row" : ""}"><td>${e.index}</td><td>${e.last_pc}</td><td>${e.state_label}</td><td>${e.current_prediction}</td><td>${e.last_actual}</td><td>${e.accesses}</td><td>${e.aliased ? "YES" : "—"}</td></tr>`).join("") + `</tbody></table>`;
    } else if (tab === "btb") {
      const btb = this.simState && this.simState.btb_state;
      if (!btb) {
        el.innerHTML = `<p class="text-muted">Run a program in the Simulator workspace to populate live BTB entries.</p>`;
        return;
      }
      el.innerHTML = `<div class="mono text-muted" style="margin-bottom:8px;">Active CPU BTB — Capacity: ${btb.capacity} (${btb.replacement.toUpperCase()}) | Hits: ${btb.hits} | Misses: ${btb.misses} | Evictions: ${btb.evictions} | Ideal Mode: ${btb.ideal_mode}</div>
      <table class="tech-table mono"><thead><tr><th>Slot</th><th>Valid</th><th>Branch PC</th><th>Target PC</th><th>Hits</th><th>Updates</th></tr></thead><tbody>` +
        btb.entries.map((e) => `<tr><td>${e.slot}</td><td>${e.valid ? "1" : "0"}</td><td>${e.branch_pc}</td><td>${e.target_pc}</td><td>${e.hits}</td><td>${e.updates}</td></tr>`).join("") + `</tbody></table>`;
    } else if (tab === "ghr") {
      const st = item.final_state || {};
      const ghrBin = st.ghr_binary || "0000";
      const hist = (st.global && st.global.ghr_history) || st.ghr_history || [];
      el.innerHTML = `<div class="mono" style="margin-bottom:10px;"><strong>Current Global History Register (GHR):</strong> <span class="status-pill accent">${ghrBin}</span> (${st.ghr_width || 4} bits)</div>
        <div class="mono text-muted">Recent GHR Shift Timeline: ${hist.length ? hist.join(" → ") : "Execute sequence to observe shifts"}</div>`;
    } else if (tab === "lht") {
      const lht = (item.final_state && item.final_state.lht) || (item.final_state && item.final_state.local && item.final_state.local.lht) || [];
      el.innerHTML = `<table class="tech-table mono"><thead><tr><th>LHT Index</th><th>Local History (Binary)</th><th>Decimal</th><th>Last PC</th></tr></thead><tbody>` +
        lht.map((r) => `<tr class="${r.last_pc !== "—" ? "changed-row" : ""}"><td>${r.index}</td><td>${r.history_binary}</td><td>${r.history}</td><td>${r.last_pc}</td></tr>`).join("") + `</tbody></table>`;
    } else if (tab === "tournament") {
      const st = item.final_state || {};
      const ct = st.choice_table || [];
      el.innerHTML = `<div class="mono" style="margin-bottom:8px;">Local Selected: <strong>${st.local_selected_count || 0}</strong> | Global Selected: <strong>${st.global_selected_count || 0}</strong></div>
      <table class="tech-table mono"><thead><tr><th>Choice Index</th><th>Counter</th><th>State</th><th>Accesses</th></tr></thead><tbody>` +
        ct.map((r) => `<tr class="${r.accesses > 0 ? "changed-row" : ""}"><td>${r.index}</td><td>${r.binary}</td><td>${r.state_label}</td><td>${r.accesses}</td></tr>`).join("") + `</tbody></table>`;
    }
  },

  /* ==================== 3. BENCHMARK WORKSPACE ==================== */
  bindBenchmarkWorkspace() {
    document.getElementById("btn-bench-run").addEventListener("click", () => this.runBenchmark());
    document.getElementById("sel-bench-chart-metric").addEventListener("change", () => this.renderBenchmarkChart());
    document.getElementById("btn-bench-select-all").addEventListener("click", () => {
      document.querySelectorAll(".bench-strat-chk").forEach((c) => { c.checked = true; });
      this.updateBenchStratCount();
    });
    document.getElementById("btn-bench-save").addEventListener("click", () => this.saveBenchmark());
    document.getElementById("btn-bench-pdf").addEventListener("click", () => this.downloadPdf());
    document.getElementById("btn-bench-csv").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/csv", { kind: "benchmark" }, "branchlab_benchmark.csv").catch(() => {});
    });
    document.getElementById("btn-bench-json").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/json", { kind: "benchmark" }, "branchlab_benchmark.json").catch(() => {});
    });

    document.querySelectorAll("#tbl-bench-results th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.getAttribute("data-col");
        if (this.benchSortCol === col) this.benchSortAsc = !this.benchSortAsc;
        else { this.benchSortCol = col; this.benchSortAsc = true; }
        if (this.lastBenchResult) this.renderBenchmarkTables(this.lastBenchResult);
      });
    });
  },

  updateBenchStratCount() {
    const n = document.querySelectorAll(".bench-strat-chk:checked").length;
    document.getElementById("bench-strat-count").textContent = n;
  },

  async runBenchmark() {
    const wid = document.getElementById("bench-sel-workload").value;
    const wl = this.workloads.find((w) => w.id === wid);
    const source = wl ? wl.source : this.getEditorSource();
    const cfg = this.getConfigFromUI();
    if (wl) {
      cfg.initial_registers = wl.initial_registers || {};
      cfg.initial_memory = wl.initial_memory || {};
    }
    const strategies = Array.from(document.querySelectorAll(".bench-strat-chk:checked")).map((c) => c.value);
    const baseline = document.getElementById("sel-bench-baseline").value;

    document.getElementById("bench-verify-status").textContent = "Running benchmark across selected strategies...";
    const res = await BranchLabAPI.request("/api/benchmark/run", "POST", {
      source,
      config: cfg,
      strategies,
      baseline_strategy: baseline,
      table_sizes: [4, 8, 16, 32],
    });
    if (!res.ok) {
      document.getElementById("bench-verify-status").innerHTML = `<span class="text-err">Benchmark error: ${this._esc(res.error || "failed")}</span>`;
      return;
    }
    this.lastBenchResult = res;
    document.getElementById("bench-verify-status").innerHTML = res.all_verified
      ? `<span class="status-pill ok">REFERENCE ORACLE: ALL ${res.results.length} STRATEGIES VERIFIED</span> <span class="text-muted" style="margin-left:8px;">Baseline: ${this._esc(res.baseline_strategy)} (${res.baseline_cycles} cycles)</span>`
      : `<span class="status-pill err">VERIFICATION WARNING: ONE OR MORE STRATEGIES FAILED OR INCOMPLETE</span>`;
    this.renderBenchmarkChart();
    this.renderBenchmarkTables(res);
  },

  renderBenchmarkChart() {
    const bench = this.lastBenchResult;
    if (!bench) return;
    const metric = document.getElementById("sel-bench-chart-metric").value;
    const metaMap = {
      total_cycles: { title: "Total Clock Cycles by Strategy", unit: "", color: "#6C93B0" },
      cpi: { title: "Cycles Per Retired Instruction (CPI)", unit: "", color: "#6C93B0", decimals: 2 },
      direction_accuracy_pct: { title: "Direction Prediction Accuracy (%)", unit: "%", color: "#7FA886", maxVal: 100 },
      next_pc_accuracy_pct: { title: "Next-PC Prediction Accuracy (%)", unit: "%", color: "#7FA886", maxVal: 100 },
      speedup: { title: "Speedup Relative to Baseline (x)", unit: "x", color: "#6C93B0", decimals: 2 },
      flushed_instructions: { title: "Flushed Speculative Instructions", unit: "", color: "#C47474" },
      total_unique_stalled_cycles: { title: "Total Unique Stalled Cycles", unit: "", color: "#C29864" },
    };
    const info = metaMap[metric] || metaMap.total_cycles;
    document.getElementById("bench-chart-title").textContent = info.title;
    const labels = bench.results.map((r) => r.strategy_name);
    const values = bench.results.map((r) => r.metrics[metric]);
    MicroCharts.drawHorizontalBarChart(document.getElementById("chart-bench-primary"), labels, values, info);
  },

  renderBenchmarkTables(bench) {
    const rows = [...bench.results];
    const col = this.benchSortCol;
    const asc = this.benchSortAsc ? 1 : -1;
    rows.sort((a, b) => {
      const va = col === "strategy_name" ? a.strategy_name : a.metrics[col];
      const vb = col === "strategy_name" ? b.strategy_name : b.metrics[col];
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      return va > vb ? asc : va < vb ? -asc : 0;
    });

    const fmt = (v, suf = "") => (v === null || v === undefined ? "N/A" : `${v}${suf}`);
    document.querySelector("#tbl-bench-results tbody").innerHTML = rows.map((r) => {
      const m = r.metrics;
      return `<tr>
        <td><strong>${this._esc(r.strategy_name)}</strong></td>
        <td class="mono"><strong>${m.total_cycles}</strong></td>
        <td class="mono">${fmt(m.cpi)}</td>
        <td class="mono">${fmt(m.direction_accuracy_pct, "%")}</td>
        <td class="mono">${fmt(m.speedup, "x")}</td>
        <td><span class="status-pill ${r.verified ? "ok" : "err"}">${r.verified ? "PASS" : "FAIL"}</span></td>
      </tr>`;
    }).join("");

    document.querySelector("#tbl-bench-advanced tbody").innerHTML = rows.map((r) => {
      const m = r.metrics;
      return `<tr>
        <td>${this._esc(r.strategy_name)}</td>
        <td class="mono">${fmt(m.ipc)}</td>
        <td class="mono">${fmt(m.next_pc_accuracy_pct, "%")}</td>
        <td class="mono">${m.flushed_instructions}</td>
        <td class="mono">${m.control_stall_cycles} / ${m.data_stall_cycles} / ${m.structural_stall_cycles}</td>
        <td class="mono">${m.btb_hits} / ${m.btb_misses}</td>
        <td class="mono">${fmt(m.pipeline_utilization_pct, "%")}</td>
        <td class="mono">${r.total_memory_bits}</td>
      </tr>`;
    }).join("");

    const sweep = bench.size_sweep || [];
    const sweepEl = document.getElementById("bench-sweep-container");
    if (sweep.length) {
      sweepEl.innerHTML = `<h4 style="font-size:12px; color:var(--text-secondary); margin-bottom:6px;">BHT / LHT Table Size Sensitivity Sweep</h4>
      <table class="tech-table mono"><thead><tr><th>Strategy</th><th>Table Size</th><th>Cycles</th><th>Dir Accuracy</th><th>Aliasing Events</th><th>Storage (bits)</th></tr></thead><tbody>` +
        sweep.map((s) => `<tr><td>${this._esc(s.strategy_name)}</td><td>${s.table_size}</td><td>${s.total_cycles}</td><td>${fmt(s.direction_accuracy_pct, "%")}</td><td>${s.bht_aliasing_events}</td><td>${s.predictor_memory_bits}</td></tr>`).join("") +
        `</tbody></table>`;
    } else {
      sweepEl.innerHTML = "";
    }
  },

  /* ==================== 4. SECURITY WORKSPACE (GUIDED 5-STEP) ==================== */
  bindSecurityWorkspace() {
    document.getElementById("btn-sec-run").addEventListener("click", () => this.runSecurityLab());
    document.querySelectorAll("#sec-stepper .step-btn").forEach((b) => {
      b.addEventListener("click", () => {
        this.secStep = Number(b.getAttribute("data-secstep"));
        this.renderSecurityStep();
      });
    });
    document.getElementById("btn-sec-prev").addEventListener("click", () => {
      if (this.secStep > 1) { this.secStep--; this.renderSecurityStep(); }
    });
    document.getElementById("btn-sec-next").addEventListener("click", () => {
      if (this.secStep < 5) { this.secStep++; this.renderSecurityStep(); }
    });
  },

  async runSecurityLab() {
    const res = await BranchLabAPI.request("/api/security-lab/run", "POST", {
      access_index: Number(document.getElementById("sec-access-idx").value),
      synthetic_secret_value: Number(document.getElementById("sec-secret-val").value),
      mitigation: document.getElementById("sec-mitigation").value,
    });
    if (!res.ok) return;
    this.lastSecResult = res.experiment;
    this.renderSecurityStep();
  },

  renderSecurityStep() {
    const exp = this.lastSecResult;
    if (!exp) return;

    document.querySelectorAll("#sec-stepper .step-btn").forEach((b) => {
      b.classList.toggle("active", Number(b.getAttribute("data-secstep")) === this.secStep);
    });
    document.getElementById("btn-sec-prev").disabled = this.secStep === 1;
    document.getElementById("btn-sec-next").disabled = this.secStep === 5;

    const pill = document.getElementById("sec-status-pill");
    if (this.secStep < 3) {
      pill.textContent = "PENDING BRANCH RECOVERY";
      pill.className = "status-pill";
    } else {
      pill.textContent = exp.side_channel_observable ? "SIDE-CHANNEL OBSERVABLE" : "NO RESTRICTED LEAK";
      pill.className = `status-pill ${exp.side_channel_observable ? "err" : "ok"}`;
    }

    const titleEl = document.getElementById("sec-step-title");
    const bodyEl = document.getElementById("sec-step-body");

    if (this.secStep === 1) {
      titleEl.textContent = "Step 1 — Initial Architectural & Cache State";
      bodyEl.innerHTML = `<p style="margin-bottom:10px;">Public array bounds are <code>0..${exp.array_bounds - 1}</code>. The probe cache starts completely flushed (all 16 lines invalid). Requested index is <code>${exp.access_index}</code> (${exp.out_of_bounds ? "<strong>Out-of-Bounds</strong>" : "In-Bounds"}).</p>
      <table class="tech-table mono"><thead><tr><th>Component</th><th>Initial Value</th></tr></thead><tbody>
        <tr><td>Architectural R_temp / R_probe</td><td>0 / 0</td></tr>
        <tr><td>Branch Predictor History</td><td>Trained TAKEN on prior valid in-bounds accesses</td></tr>
        <tr><td>Synthetic Cache (16 lines)</td><td>Empty (Miss latency = 120 cycles, Hit = 4 cycles)</td></tr>
        <tr><td>Active Mitigation</td><td>${this._esc(exp.mitigation.name)}</td></tr>
      </tbody></table>`;
    } else if (this.secStep === 2) {
      titleEl.textContent = "Step 2 — Speculative Execution Window";
      const step2 = exp.timeline[1] || exp.timeline[0];
      bodyEl.innerHTML = `<p style="margin-bottom:10px;">${this._esc(step2 ? step2.detail : "")}</p>
      <div class="mono text-muted" style="margin-bottom:8px;">Simulated Cache Lines Loaded During Window: ${exp.inferred_slots.length ? exp.inferred_slots.map((s) => `Line ${s}`).join(", ") : "None"}</div>
      <table class="tech-table"><thead><tr><th>Step</th><th>Cycle</th><th>Phase</th><th>Detail</th></tr></thead><tbody>` +
        exp.timeline.slice(0, 2).map((t) => `<tr><td class="mono">${t.step}</td><td class="mono">${t.cycle}</td><td><strong>${this._esc(t.phase)}</strong></td><td class="wrap">${this._esc(t.detail)}</td></tr>`).join("") + `</tbody></table>`;
    } else if (this.secStep === 3) {
      titleEl.textContent = "Step 3 — Branch Resolution & Architectural Rollback";
      bodyEl.innerHTML = `<p style="margin-bottom:10px;">When the bounds check resolves, any wrong-path architectural register updates are discarded. However, unless mitigated, cache lines fetched during speculation remain present in the simulated cache.</p>
      <table class="tech-table"><thead><tr><th>Step</th><th>Cycle</th><th>Phase</th><th>Detail</th></tr></thead><tbody>` +
        exp.timeline.map((t) => `<tr><td class="mono">${t.step}</td><td class="mono">${t.cycle}</td><td><strong>${this._esc(t.phase)}</strong></td><td class="wrap">${this._esc(t.detail)}</td></tr>`).join("") + `</tbody></table>`;
    } else if (this.secStep === 4) {
      titleEl.textContent = "Step 4 — Architectural vs. Microarchitectural Timing Effects";
      bodyEl.innerHTML = `<table class="tech-table mono" style="margin-bottom:12px;">
        <thead><tr><th>State Layer</th><th>Before</th><th>After Recovery</th></tr></thead>
        <tbody>
          <tr><td>Architectural R_temp</td><td>${exp.architectural_before.R_temp}</td><td>${exp.architectural_after.R_temp} (Rolled Back: ${exp.architectural_after.architectural_rolled_back})</td></tr>
          <tr><td>Cached Probe Slots</td><td>None</td><td>${exp.inferred_slots.length ? exp.inferred_slots.map((s) => `Line ${s}`).join(", ") : "None (Clean)"}</td></tr>
        </tbody>
      </table>
      <canvas id="chart-sec-timing" class="chart-canvas"></canvas>`;
      const labels = exp.timing_probe.map((p) => `L${p.slot}`);
      const vals = exp.timing_probe.map((p) => p.synthetic_latency_cycles);
      const cols = exp.timing_probe.map((p) => (p.cached ? "#C47474" : "#494E56"));
      MicroCharts.drawBarChart(document.getElementById("chart-sec-timing"), labels, vals, { colors: cols, maxVal: 140, unit: "c" });
    } else {
      titleEl.textContent = "Step 5 — Mitigation Performance vs. Security Trade-Offs";
      bodyEl.innerHTML = `<p style="margin-bottom:10px;">Conceptual comparison of mitigation profiles under synthetic model assumptions (total cycles for active run: <strong>${exp.synthetic_total_cycles}</strong>).</p>
      <table class="tech-table"><thead><tr><th>Mitigation</th><th>Blocks Side Channel</th><th>Extra Latency</th><th>Relative Throughput</th><th>Mechanism</th></tr></thead><tbody>` +
        exp.mitigation_comparison.map((m) => `<tr class="${m.id === exp.mitigation.id ? "changed-row" : ""}"><td><strong>${this._esc(m.name)}</strong></td><td><span class="status-pill ${m.blocks_side_channel ? "ok" : "err"}">${m.blocks_side_channel ? "YES" : "NO"}</span></td><td class="mono">+${m.extra_latency_cycles} cyc</td><td class="mono">${m.relative_throughput_pct}%</td><td class="wrap">${this._esc(m.summary)}</td></tr>`).join("") + `</tbody></table>`;
    }
  },

  /* ==================== 5. REFERENCE, EXPERIMENTS & REPORTS ==================== */
  bindReferenceWorkspace() {
    document.querySelectorAll(".ref-nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ref = btn.getAttribute("data-ref");
        document.querySelectorAll(".ref-nav-btn").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".ref-section").forEach((s) => s.classList.toggle("active", s.id === `ref-${ref}`));
      });
    });

    document.getElementById("inp-ref-search").addEventListener("input", (e) => {
      const q = e.target.value.trim().toLowerCase();
      document.querySelectorAll(".ref-nav-btn").forEach((btn) => {
        btn.style.display = !q || btn.textContent.toLowerCase().includes(q) ? "block" : "none";
      });
    });

    document.getElementById("btn-exp-save-sim").addEventListener("click", () => this.saveSimulation());
    document.getElementById("btn-exp-save-prog").addEventListener("click", () => this.saveProgram());
    document.getElementById("btn-exp-save-bench").addEventListener("click", () => this.saveBenchmark());
    document.getElementById("btn-exp-refresh").addEventListener("click", () => this.refreshExperiments());

    document.getElementById("btn-rep-pdf").addEventListener("click", () => this.downloadPdf());
    document.getElementById("btn-rep-trace-csv").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/csv", { kind: "trace" }, "branchlab_trace.csv").catch(() => {});
    });
    document.getElementById("btn-rep-bench-csv").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/csv", { kind: "benchmark" }, "branchlab_benchmark.csv").catch(() => {});
    });
    document.getElementById("btn-rep-json").addEventListener("click", () => {
      BranchLabAPI.download("/api/reports/json", { kind: "simulation" }, "branchlab_simulation.json").catch(() => {});
    });
  },

  downloadPdf() {
    const titleEl = document.getElementById("inp-report-title");
    const name = (titleEl && titleEl.value.trim()) || "BranchLab_Report";
    BranchLabAPI.download("/api/reports/pdf", { experiment_name: name }, `${name}.pdf`).catch(() => {});
  },

  async saveSimulation() {
    const name = document.getElementById("inp-exp-name").value.trim() || "Simulation_Run";
    const res = await BranchLabAPI.request("/api/experiments/save-simulation", "POST", {
      experiment_name: name,
      workload_id: this.activeWorkload ? this.activeWorkload.id : null,
      seed: this.activeWorkload ? this.activeWorkload.seed : null,
    });
    if (res.ok) {
      this.setStatusPill(`SAVED RUN #${res.id}`, "ok");
      await this.refreshExperiments();
    }
  },

  async saveProgram() {
    const name = document.getElementById("inp-exp-name").value.trim() || "Saved_Program";
    const res = await BranchLabAPI.request("/api/experiments/save-program", "POST", {
      name,
      source: this.getEditorSource(),
      workload_id: this.activeWorkload ? this.activeWorkload.id : null,
    });
    if (res.ok) await this.refreshExperiments();
  },

  async saveBenchmark() {
    const name = document.getElementById("inp-exp-name").value.trim() || "Benchmark_Run";
    const res = await BranchLabAPI.request("/api/experiments/save-benchmark", "POST", {
      experiment_name: name,
      workload_id: this.activeWorkload ? this.activeWorkload.id : null,
    });
    if (res.ok) await this.refreshExperiments();
  },

  async refreshExperiments() {
    const res = await BranchLabAPI.request("/api/experiments");
    if (!res.ok) return;

    const simBody = document.querySelector("#tbl-saved-sims tbody");
    simBody.innerHTML = res.simulations.map((s) =>
      `<tr><td class="mono">${s.id}</td><td>${this._esc(s.experiment_name)}</td><td class="mono">${this._esc(s.config.branch_strategy)}</td><td class="mono">${s.metrics.total_cycles}</td><td class="mono">${s.metrics.cpi ?? "N/A"}</td><td><button class="btn btn-sm" data-open-sim="${s.id}">Reopen</button> <button class="btn btn-sm btn-danger" data-del-kind="simulation" data-del-id="${s.id}">Delete</button></td></tr>`
    ).join("") || `<tr><td colspan="6" class="text-muted">No saved simulations yet.</td></tr>`;

    const benchBody = document.querySelector("#tbl-saved-benchmarks tbody");
    benchBody.innerHTML = res.benchmarks.map((b) =>
      `<tr><td class="mono">${b.id}</td><td>${this._esc(b.experiment_name)}</td><td class="mono">${this._esc(b.baseline_strategy)}</td><td><span class="status-pill ${b.all_verified ? "ok" : "err"}">${b.all_verified ? "PASS" : "FAIL"}</span></td><td><button class="btn btn-sm" data-open-bench="${b.id}">View</button> <button class="btn btn-sm btn-danger" data-del-kind="benchmark" data-del-id="${b.id}">Delete</button></td></tr>`
    ).join("") || `<tr><td colspan="5" class="text-muted">No saved benchmarks yet.</td></tr>`;

    const progBody = document.querySelector("#tbl-saved-programs tbody");
    progBody.innerHTML = res.programs.map((p) =>
      `<tr><td class="mono">${p.id}</td><td>${this._esc(p.name)}</td><td class="mono">${this._esc(p.created_at)}</td><td><button class="btn btn-sm" data-open-prog="${p.id}">Load</button> <button class="btn btn-sm btn-danger" data-del-kind="program" data-del-id="${p.id}">Delete</button></td></tr>`
    ).join("") || `<tr><td colspan="4" class="text-muted">No saved programs yet.</td></tr>`;

    simBody.querySelectorAll("[data-open-sim]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const item = res.simulations.find((x) => x.id === Number(btn.getAttribute("data-open-sim")));
        if (!item) return;
        this.setEditorSource(item.source_code);
        document.getElementById("sel-strategy").value = item.config.branch_strategy;
        document.getElementById("sel-resolve").value = item.config.branch_resolution_stage;
        document.getElementById("chk-forwarding").checked = item.config.forwarding_enabled;
        document.getElementById("sel-mem-arch").value = item.config.memory_architecture;
        await this.assembleAndLoad();
        await this.runAll(false);
        this.switchWorkspace("simulator");
      });
    });

    benchBody.querySelectorAll("[data-open-bench]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = res.benchmarks.find((x) => x.id === Number(btn.getAttribute("data-open-bench")));
        if (!item) return;
        this.lastBenchResult = item.results;
        this.renderBenchmarkTables(item.results);
        this.switchWorkspace("benchmark");
        this.renderBenchmarkChart();
      });
    });

    progBody.querySelectorAll("[data-open-prog]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const item = res.programs.find((x) => x.id === Number(btn.getAttribute("data-open-prog")));
        if (!item) return;
        this.activeWorkload = null;
        this.setEditorSource(item.source_code);
        await this.assembleAndLoad();
        this.switchWorkspace("simulator");
      });
    });

    document.querySelectorAll("[data-del-kind]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await BranchLabAPI.request(`/api/experiments/${btn.getAttribute("data-del-kind")}/${btn.getAttribute("data-del-id")}`, "DELETE");
        await this.refreshExperiments();
      });
    });
  },

  /* ==================== Popovers & Theme ==================== */
  bindPopoversAndTheme() {
    const wirePop = (btnId, menuId) => {
      const btn = document.getElementById(btnId);
      const menu = document.getElementById(menuId);
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        document.querySelectorAll(".popover-menu").forEach((m) => { if (m !== menu) m.classList.remove("open"); });
        menu.classList.toggle("open");
      });
      menu.addEventListener("click", (e) => e.stopPropagation());
    };
    wirePop("btn-bench-strats-toggle", "bench-strats-menu");
    wirePop("btn-bench-export-toggle", "bench-export-menu");
    document.addEventListener("click", () => {
      document.querySelectorAll(".popover-menu").forEach((m) => m.classList.remove("open"));
    });

    const applyThemeLabel = (theme) => {
      const txt = `Theme: ${theme === "dark" ? "Dark" : "Light"}`;
      ["btn-theme-toggle", "btn-explore-theme", "btn-landing-theme"].forEach((id) => {
        const b = document.getElementById(id);
        if (b) b.textContent = txt;
      });
    };
    const toggleTheme = () => {
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      applyThemeLabel(next);
      if (this.lastBenchResult) this.renderBenchmarkChart();
      if (this.lastSecResult && this.secStep === 4) this.renderSecurityStep();
      if (window.ExploreApp && this.currentMode === "explore") ExploreApp.renderCurrentLesson();
    };
    ["btn-theme-toggle", "btn-explore-theme", "btn-landing-theme"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.addEventListener("click", toggleTheme);
    });
  },

  _esc(s) {
    return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  },
};

document.addEventListener("DOMContentLoaded", () => App.init());
