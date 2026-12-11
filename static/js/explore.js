/* BranchLab Explore Mode — 6 Guided Interactive Lessons Backed by the Real Engine */

const ExploreApp = {
  parentApp: null,
  currentLesson: 1,

  // Lesson 1 state
  l1Data: null,
  l1CycleIdx: 0,
  l1ShowTech: false,

  // Lesson 2 state
  l2Count: 5,
  l2Data: null,
  l2CycleIdx: 0,

  // Lesson 3 state
  l3Match: true,
  l3UserGuess: null,
  l3Data: null,
  l3Revealed: false,

  // Lesson 4 state (Central Lesson)
  l4Strategy: "two_bit",
  l4RunData: null,
  l4CycleIdx: 0,
  l4CompareData: null,

  // Lesson 5 state
  l5Strategy: "two_bit",
  l5Outcomes: [],
  l5Data: null,

  // Lesson 6 state
  l6Mitigation: "none",
  l6Secret: 11,
  l6Data: null,

  init(appRef) {
    this.parentApp = appRef;
    document.querySelectorAll("#explore-lesson-nav .lesson-pill").forEach((btn) => {
      btn.addEventListener("click", () => this.goToLesson(Number(btn.getAttribute("data-lesson"))));
    });
    document.getElementById("btn-lesson-prev").addEventListener("click", () => {
      if (this.currentLesson > 1) this.goToLesson(this.currentLesson - 1);
    });
    document.getElementById("btn-lesson-next").addEventListener("click", () => {
      if (this.currentLesson < 6) this.goToLesson(this.currentLesson + 1);
    });
    this.goToLesson(1);
  },

  onModeVisible() {
    this.renderCurrentLesson();
  },

  async goToLesson(num) {
    this.currentLesson = Math.max(1, Math.min(6, num));
    document.querySelectorAll("#explore-lesson-nav .lesson-pill").forEach((b) => {
      b.classList.toggle("active", Number(b.getAttribute("data-lesson")) === this.currentLesson);
    });
    document.getElementById("btn-lesson-prev").disabled = this.currentLesson === 1;
    document.getElementById("btn-lesson-next").disabled = this.currentLesson === 6;

    await this.ensureLessonData(this.currentLesson);
    this.renderCurrentLesson();
  },

  async ensureLessonData(lesson) {
    if (lesson === 1 && !this.l1Data) {
      await this.loadLesson1();
    } else if (lesson === 2 && !this.l2Data) {
      await this.loadLesson2(this.l2Count);
    } else if (lesson === 3 && !this.l3Data) {
      await this.loadLesson3(this.l3Match);
    } else if (lesson === 4) {
      if (!this.l4CompareData) await this.loadLesson4Compare();
      if (!this.l4RunData) await this.loadLesson4Run(this.l4Strategy);
    } else if (lesson === 5 && !this.l5Data) {
      await this.loadLesson5();
    } else if (lesson === 6 && !this.l6Data) {
      await this.loadLesson6();
    }
  },

  renderCurrentLesson() {
    const body = document.getElementById("explore-lesson-body");
    if (!body) return;
    if (this.currentLesson === 1) this.renderLesson1(body);
    else if (this.currentLesson === 2) this.renderLesson2(body);
    else if (this.currentLesson === 3) this.renderLesson3(body);
    else if (this.currentLesson === 4) this.renderLesson4(body);
    else if (this.currentLesson === 5) this.renderLesson5(body);
    else if (this.currentLesson === 6) this.renderLesson6(body);
  },

  _g(term, def) {
    return `<span class="gloss-term" title="${this._esc(def)}">${this._esc(term)}</span>`;
  },

  _esc(s) {
    return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  },

  /* ==================== LESSON 1: INSIDE A PROCESSOR ==================== */
  l1Source: `# Lesson 1: Simple Arithmetic Example\nADDI R1, R0, 7\nADDI R2, R0, 5\nADD  R3, R1, R2\nHALT`,

  async loadLesson1() {
    const res = await BranchLabAPI.request("/api/explore/run-program", "POST", {
      source: this.l1Source,
      config: { branch_strategy: "two_bit" },
    });
    if (res.ok) {
      this.l1Data = res;
      this.l1CycleIdx = 0; // Start at Cycle 1 (index 0)
    }
  },

  renderLesson1(el) {
    if (!this.l1Data) {
      el.innerHTML = `<p class="text-muted">Loading simulation...</p>`;
      return;
    }
    const snap = this.l1Data.cycles[this.l1CycleIdx] || this.l1Data.cycles[0];
    const stages = snap.pipeline_stages || {};
    const stageDesc = [
      { key: "IF", title: "1. Fetch", plain: "The processor is reading the next instruction from memory." },
      { key: "ID", title: "2. Decode", plain: "The processor is decoding what the instruction asks and reading its input registers." },
      { key: "EX", title: "3. Execute", plain: "The arithmetic unit (ALU) is calculating the result." },
      { key: "MEM", title: "4. Memory", plain: "The processor checks whether data must be read from or written to main memory." },
      { key: "WB", title: "5. Write Back", plain: "The finished result is saved back into a register." },
    ];

    // Pick a clear plain-English narration for the first instruction (dyn #1) or oldest active stage
    let activeStageKey = "IF";
    let narration = "Press Next Step to watch an instruction travel through all five processor stages.";
    for (const s of stageDesc) {
      const st = stages[s.key];
      if (st && st.instruction && st.instruction.dynamic_id === 1) {
        activeStageKey = s.key;
        narration = `Instruction #1 (${st.instruction.asm}) is in ${s.title}: ${s.plain}`;
        break;
      }
    }
    if (this.l1CycleIdx >= 5) {
      const wb = stages.WB && stages.WB.instruction ? stages.WB.instruction.asm : null;
      narration = wb
        ? `Clock Cycle ${snap.cycle}: Instruction "${wb}" completed Write Back and updated architectural state.`
        : `Clock Cycle ${snap.cycle}: The remaining instructions are finishing their five stages.`;
    }

    const rMap = {};
    (snap.nonzero_registers || []).forEach((r) => { rMap[r.name] = r.unsigned; });

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 1 of 6</div>
          <h1 class="lesson-title">Inside a Processor</h1>
          <div class="lesson-question">How does a CPU turn a single instruction into a computed result?</div>
        </div>
        <button class="btn" id="btn-l1-inspect">Inspect in Engineering Mode</button>
      </div>

      <p class="explore-prose">
        A processor (CPU) executes programs by running small steps called <strong>instructions</strong>—such as adding two numbers.
        It tracks which instruction comes next using a ${this._g("Program Counter", "A special counter storing the memory address of the next instruction to fetch.")},
        stores working numbers in tiny, fast slots called ${this._g("registers", "Small, fast storage locations inside the processor (R0 to R31).")},
        and processes every instruction through five ordered stages, advancing once per ${this._g("clock cycle", "One timing step of the processor.")}.
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <button class="btn" id="btn-l1-prev" ${this.l1CycleIdx === 0 ? "disabled" : ""}>Previous Cycle</button>
            <button class="btn btn-primary" id="btn-l1-next" ${this.l1CycleIdx >= this.l1Data.cycles.length - 1 ? "disabled" : ""}>Next Cycle</button>
            <button class="btn btn-ghost" id="btn-l1-reset">Restart</button>
            <span class="status-pill accent">Cycle ${snap.cycle} of ${this.l1Data.cycles.length}</span>
          </div>
          <label class="field-inline">
            <input type="checkbox" id="chk-l1-tech" ${this.l1ShowTech ? "checked" : ""}> Show Technical Details
          </label>
        </div>

        <div class="explore-pipeline-grid">
          ${stageDesc.map((s) => {
            const st = stages[s.key] || {};
            const hasInstr = Boolean(st.instruction);
            const isFocus = hasInstr && st.instruction.dynamic_id === 1;
            return `<div class="ex-stage ${isFocus ? "active" : ""}" data-st="${s.key}">
              <div class="ex-stage-num">${s.key}</div>
              <div class="ex-stage-title">${s.title}</div>
              <div class="ex-stage-body">${hasInstr ? `#${st.instruction.dynamic_id}: ${this._esc(st.instruction.asm)}` : "Idle"}</div>
            </div>`;
          }).join("")}
        </div>

        <div class="narration-box">${this._esc(narration)}</div>

        <div class="interpretation-box">
          <strong>Observed Result (Real CPU Engine):</strong>
          Registers so far — <code>R1 = ${rMap.R1 ?? 0}</code>, <code>R2 = ${rMap.R2 ?? 0}</code>, <code>R3 (R1 + R2) = ${rMap.R3 ?? 0}</code>.
          ${snap.halted ? "All instructions have completed cleanly (7 + 5 = 12)." : "Step forward until Cycle 7 to watch 7 + 5 = 12 finish Write Back into R3."}
        </div>

        ${this.l1ShowTech ? `
          <div style="border-top:1px solid var(--border); padding-top:10px;" class="mono">
            <div><strong>Program Counter (PC):</strong> ${snap.pc_hex} &nbsp;|&nbsp; <strong>Retired:</strong> ${snap.metrics.retired_instructions} &nbsp;|&nbsp; <strong>ALU:</strong> ${snap.alu_info && snap.alu_info.active ? `${snap.alu_info.opcode} = ${snap.alu_info.result}` : "Idle"}</div>
            <pre style="margin-top:8px; padding:8px; background:var(--bg-app); border:1px solid var(--border); font-size:12px;">${this._esc(this.l1Source)}</pre>
          </div>` : ""}
      </div>`;

    document.getElementById("btn-l1-prev").addEventListener("click", () => { if (this.l1CycleIdx > 0) { this.l1CycleIdx--; this.renderLesson1(el); } });
    document.getElementById("btn-l1-next").addEventListener("click", () => { if (this.l1CycleIdx < this.l1Data.cycles.length - 1) { this.l1CycleIdx++; this.renderLesson1(el); } });
    document.getElementById("btn-l1-reset").addEventListener("click", () => { this.l1CycleIdx = 0; this.renderLesson1(el); });
    document.getElementById("chk-l1-tech").addEventListener("change", (e) => { this.l1ShowTech = e.target.checked; this.renderLesson1(el); });
    document.getElementById("btn-l1-inspect").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        source: this.l1Source,
        strategy: "two_bit",
        runToCompletion: true,
        jumpCycle: snap.cycle,
        pane: "datapath",
        label: "Lesson 1 — Inside a Processor",
      });
    });
  },

  /* ==================== LESSON 2: WORKING IN PARALLEL ==================== */
  _l2Source(count) {
    const lines = ["# Lesson 2: Independent Instructions (Ideal Pipelining)"];
    for (let i = 1; i <= count; i++) lines.push(`ADDI R${i}, R0, ${i * 10}`);
    return lines.join("\n");
  },

  async loadLesson2(count) {
    this.l2Count = count;
    const res = await BranchLabAPI.request("/api/explore/run-program", "POST", {
      source: this._l2Source(count),
      config: { branch_strategy: "two_bit" },
    });
    if (res.ok) {
      this.l2Data = res;
      this.l2CycleIdx = 0;
    }
  },

  renderLesson2(el) {
    if (!this.l2Data) {
      el.innerHTML = `<p class="text-muted">Loading pipelining comparison...</p>`;
      return;
    }
    const seq = this.l2Data.sequential_model;
    const snap = this.l2Data.cycles[this.l2CycleIdx] || this.l2Data.cycles[0];
    const elapsed = snap.cycle;
    const stages = snap.pipeline_stages || {};
    const activeCount = ["IF", "ID", "EX", "MEM", "WB"].filter((k) => stages[k] && stages[k].instruction).length;
    const pipeDone = snap.metrics.retired_instructions;
    const seqDone = Math.min(seq.retired_instructions, Math.floor(elapsed / 5));

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 2 of 6</div>
          <h1 class="lesson-title">Working in Parallel</h1>
          <div class="lesson-question">Why is an assembly line faster than finishing one item completely before starting the next?</div>
        </div>
        <button class="btn" id="btn-l2-inspect">Inspect in Engineering Mode</button>
      </div>

      <p class="explore-prose">
        Like a factory assembly line, <strong>pipelining</strong> overlaps different stages of multiple instructions at the same time.
        While Instruction 1 is in Execute, Instruction 2 is in Decode and Instruction 3 is being Fetched.
        Notice a crucial distinction: each individual instruction still takes <strong>5 cycles</strong> from start to finish (its <em>latency</em> does not shrink),
        but the processor completes far more instructions per unit time (higher <em>throughput</em>).
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <label class="field-inline">Independent Instructions:
              <select id="sel-l2-count">
                <option value="3" ${this.l2Count === 3 ? "selected" : ""}>3 instructions</option>
                <option value="5" ${this.l2Count === 5 ? "selected" : ""}>5 instructions</option>
                <option value="8" ${this.l2Count === 8 ? "selected" : ""}>8 instructions</option>
              </select>
            </label>
            <button class="btn" id="btn-l2-prev" ${this.l2CycleIdx === 0 ? "disabled" : ""}>Previous</button>
            <button class="btn btn-primary" id="btn-l2-next" ${this.l2CycleIdx >= this.l2Data.cycles.length - 1 ? "disabled" : ""}>Next Cycle</button>
            <button class="btn" id="btn-l2-end">Jump to End</button>
          </div>
          <span class="status-pill accent">Elapsed Cycle: ${elapsed} / ${seq.pipelined_cycles}</span>
        </div>

        <div class="compare-lane-grid">
          <div class="lane-card">
            <h4>Sequential Execution (5-Stage Non-Overlapping Model)</h4>
            <div class="mono text-muted">Active now: ${seqDone < seq.retired_instructions ? 1 : 0} &middot; Completed: ${seqDone} / ${seq.retired_instructions}</div>
            <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, (elapsed / seq.sequential_cycles) * 100)}%; background:var(--text-muted);"></div></div>
            <div class="mono">Total Cycles Needed: <strong>${seq.sequential_cycles} cycles</strong> (5 per instruction)</div>
          </div>
          <div class="lane-card">
            <h4>Pipelined Execution (Real BranchLab Engine)</h4>
            <div class="mono text-muted">Active in pipeline now: ${activeCount} &middot; Completed: ${pipeDone} / ${seq.retired_instructions}</div>
            <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, (elapsed / seq.pipelined_cycles) * 100)}%;"></div></div>
            <div class="mono">Total Cycles Needed: <strong>${seq.pipelined_cycles} cycles</strong> &middot; Speedup: <strong>${seq.speedup}×</strong></div>
          </div>
        </div>

        <div class="explore-pipeline-grid">
          ${["IF", "ID", "EX", "MEM", "WB"].map((k) => {
            const st = stages[k] || {};
            return `<div class="ex-stage ${st.instruction ? "active" : ""}" data-st="${k}">
              <div class="ex-stage-num">${k}</div>
              <div class="ex-stage-body">${st.instruction ? `#${st.instruction.dynamic_id}: ${this._esc(st.instruction.asm)}` : "Empty"}</div>
            </div>`;
          }).join("")}
        </div>

        <div class="interpretation-box">
          <strong>Observed Result:</strong> Under ideal assumptions (independent instructions, no branches or memory conflicts),
          completing ${seq.retired_instructions} instructions took <strong>${seq.pipelined_cycles} cycles</strong> pipelined versus
          <strong>${seq.sequential_cycles} cycles</strong> sequentially—a <strong>${seq.speedup}× speedup</strong> in throughput
          (real engine ${this._g("CPI", "Cycles Per Retired Instruction: average clock cycles needed to retire each instruction.")} = <code>${this.l2Data.final_metrics.cpi}</code>).
        </div>
      </div>`;

    document.getElementById("sel-l2-count").addEventListener("change", async (e) => {
      await this.loadLesson2(Number(e.target.value));
      this.renderLesson2(el);
    });
    document.getElementById("btn-l2-prev").addEventListener("click", () => { if (this.l2CycleIdx > 0) { this.l2CycleIdx--; this.renderLesson2(el); } });
    document.getElementById("btn-l2-next").addEventListener("click", () => { if (this.l2CycleIdx < this.l2Data.cycles.length - 1) { this.l2CycleIdx++; this.renderLesson2(el); } });
    document.getElementById("btn-l2-end").addEventListener("click", () => { this.l2CycleIdx = this.l2Data.cycles.length - 1; this.renderLesson2(el); });
    document.getElementById("btn-l2-inspect").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        source: this._l2Source(this.l2Count),
        strategy: "two_bit",
        runToCompletion: true,
        pane: "timing",
        label: `Lesson 2 — ${this.l2Count} Independent Instructions`,
      });
    });
  },

  /* ==================== LESSON 3: THE DECISION PROBLEM ==================== */
  _l3Source(match) {
    const entered = match ? 42 : 99;
    return `# Lesson 3: Access Code Decision (BEQ Branch)\nADDI R1, R0, 42       # Expected code = 42\nADDI R2, R0, ${entered}       # Entered code = ${entered}\nBEQ  R1, R2, granted  # Branch TAKEN if R1 == R2\nADDI R3, R0, 0        # Not-Taken path: Access Denied (R3 = 0)\nJUMP done\ngranted:\nADDI R3, R0, 1        # Taken path: Access Granted (R3 = 1)\ndone:\nHALT`;
  },

  async loadLesson3(match) {
    this.l3Match = match;
    const res = await BranchLabAPI.request("/api/explore/run-program", "POST", {
      source: this._l3Source(match),
      config: { branch_strategy: "always_not_taken", branch_resolution_stage: "EX" },
    });
    if (res.ok) this.l3Data = res;
  },

  renderLesson3(el) {
    const m = this.l3Data ? this.l3Data.final_metrics : null;
    const branchEv = this.l3Data ? this.l3Data.trace.find((t) => t.event_type === "BRANCH_MISPREDICT" || t.event_type === "BRANCH_RESOLVED") : null;
    const lastRegs = this.l3Data && this.l3Data.cycles.length ? this.l3Data.cycles[this.l3Data.cycles.length - 1].nonzero_registers : [];
    const r3 = (lastRegs.find((r) => r.name === "R3") || { unsigned: 0 }).unsigned;

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 3 of 6</div>
          <h1 class="lesson-title">The Decision Problem</h1>
          <div class="lesson-question">What happens to the assembly line when the program reaches an "if" decision?</div>
        </div>
        <button class="btn" id="btn-l3-inspect">Inspect in Engineering Mode</button>
      </div>

      <p class="explore-prose">
        Real programs constantly make decisions—such as checking whether an entered passcode matches the stored code.
        In a CPU, this is a ${this._g("branch", "An instruction that may change the next execution path depending on a condition.")} instruction
        (here, <code>BEQ R1, R2, granted</code>). The problem is timing: the Fetch stage must choose the <em>next</em> instruction immediately,
        before the Execute stage finishes comparing <code>R1</code> and <code>R2</code>. This uncertainty is called a <strong>control hazard</strong>.
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <span class="text-muted">1. Choose actual scenario:</span>
            <button class="btn ${this.l3Match ? "btn-primary" : ""}" id="btn-l3-match">Codes Match (42 == 42 → Taken)</button>
            <button class="btn ${!this.l3Match ? "btn-primary" : ""}" id="btn-l3-mismatch">Codes Mismatch (42 != 99 → Not Taken)</button>
          </div>
          <div class="explore-controls-group">
            <span class="text-muted">2. Your guess (optional):</span>
            <button class="btn btn-sm ${this.l3UserGuess === true ? "btn-primary" : ""}" id="btn-l3-g-t">Taken</button>
            <button class="btn btn-sm ${this.l3UserGuess === false ? "btn-primary" : ""}" id="btn-l3-g-n">Not Taken</button>
            <button class="btn btn-primary" id="btn-l3-run">Run &amp; Reveal</button>
          </div>
        </div>

        <svg viewBox="0 0 640 165" style="width:100%; max-width:680px; height:165px; background:var(--bg-app); border:1px solid var(--border);">
          <rect x="210" y="14" width="220" height="40" rx="3" class="dp-box active" />
          <text x="320" y="32" class="dp-label" text-anchor="middle">BEQ R1, R2, granted</text>
          <text x="320" y="46" class="dp-sub" text-anchor="middle">Does Entered Code == 42?</text>
          <path d="M 260 54 L 150 104" class="dp-wire ${this.l3Revealed && this.l3Match ? "active" : ""}" />
          <path d="M 380 54 L 490 104" class="dp-wire ${this.l3Revealed && !this.l3Match ? "active" : ""}" />
          <text x="180" y="76" class="dp-label" text-anchor="middle">YES (Taken)</text>
          <text x="460" y="76" class="dp-label" text-anchor="middle">NO (Not Taken)</text>
          <rect x="55" y="104" width="190" height="44" rx="3" class="dp-box ${this.l3Revealed && this.l3Match ? "active" : ""}" />
          <text x="150" y="124" class="dp-label" text-anchor="middle">PC → granted</text>
          <text x="150" y="139" class="dp-sub" text-anchor="middle">ADDI R3, R0, 1 (Granted)</text>
          <rect x="395" y="104" width="190" height="44" rx="3" class="dp-box ${this.l3Revealed && !this.l3Match ? "active" : ""}" />
          <text x="490" y="124" class="dp-label" text-anchor="middle">PC → PC + 4</text>
          <text x="490" y="139" class="dp-sub" text-anchor="middle">ADDI R3, R0, 0 (Denied)</text>
        </svg>

        ${this.l3Revealed && m ? `
          <div class="interpretation-box">
            <strong>Real Engine Outcome:</strong> Branch was <strong>${this.l3Match ? "TAKEN" : "NOT TAKEN"}</strong>
            (Result <code>R3 = ${r3}</code>, ${r3 === 1 ? "Access Granted" : "Access Denied"}).
            ${this.l3UserGuess !== null ? ` Your guess was <strong>${this.l3UserGuess === this.l3Match ? "correct" : "incorrect"}</strong>.` : ""}
            ${branchEv ? ` Engine log: <code>${this._esc(branchEv.description)}</code>.` : ""}
            Total cycles: <strong>${m.total_cycles}</strong> | Flushed wrong-path instructions: <strong>${m.flushed_instructions}</strong>.
          </div>` : `<div class="narration-box">Select a scenario and click <strong>Run &amp; Reveal</strong> to execute this real branch instruction on BranchLab's 5-stage CPU.</div>`}
      </div>`;

    document.getElementById("btn-l3-match").addEventListener("click", async () => { this.l3Revealed = false; await this.loadLesson3(true); this.renderLesson3(el); });
    document.getElementById("btn-l3-mismatch").addEventListener("click", async () => { this.l3Revealed = false; await this.loadLesson3(false); this.renderLesson3(el); });
    document.getElementById("btn-l3-g-t").addEventListener("click", () => { this.l3UserGuess = true; this.renderLesson3(el); });
    document.getElementById("btn-l3-g-n").addEventListener("click", () => { this.l3UserGuess = false; this.renderLesson3(el); });
    document.getElementById("btn-l3-run").addEventListener("click", async () => { await this.loadLesson3(this.l3Match); this.l3Revealed = true; this.renderLesson3(el); });
    document.getElementById("btn-l3-inspect").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        source: this._l3Source(this.l3Match),
        strategy: "always_not_taken",
        runToCompletion: true,
        pane: "trace",
        label: "Lesson 3 — The Decision Problem (BEQ)",
      });
    });
  },

  /* ==================== LESSON 4: WAIT, GUESS OR RESTART? (CENTRAL) ==================== */
  _l4Source() {
    const wl = this.parentApp && this.parentApp.workloads.find((w) => w.id === "w08_simple_counting_loop");
    return wl ? wl.source : "ADDI R1, R0, 10\nADDI R2, R0, 0\nloop:\nADD R2, R2, R1\nSUBI R1, R1, 1\nBGT R1, R0, loop\nHALT";
  },

  async loadLesson4Compare() {
    const res = await BranchLabAPI.request("/api/explore/compare-strategies", "POST", {
      source: this._l4Source(),
      strategies: ["stall_until_resolution", "sequential_flush", "two_bit"],
      baseline_strategy: "stall_until_resolution",
      config: { branch_resolution_stage: "EX", forwarding_enabled: true },
    });
    if (res.ok) this.l4CompareData = res;
  },

  async loadLesson4Run(strategy) {
    this.l4Strategy = strategy;
    const res = await BranchLabAPI.request("/api/explore/run-program", "POST", {
      source: this._l4Source(),
      config: { branch_strategy: strategy, branch_resolution_stage: "EX", forwarding_enabled: true },
    });
    if (res.ok) {
      this.l4RunData = res;
      // Jump to first interesting branch/stall/flush cycle if available
      const interesting = res.cycles.findIndex((c) => c.hazards_this_cycle && c.hazards_this_cycle.length > 0);
      this.l4CycleIdx = interesting >= 0 ? interesting : 0;
    }
  },

  renderLesson4(el) {
    if (!this.l4CompareData || !this.l4RunData) {
      el.innerHTML = `<p class="text-muted">Running real multi-strategy comparison...</p>`;
      return;
    }
    const rows = this.l4CompareData.results || [];
    const byId = {};
    rows.forEach((r) => { byId[r.strategy] = r; });
    const stallC = byId.stall_until_resolution ? byId.stall_until_resolution.metrics.total_cycles : 0;
    const predC = byId.two_bit ? byId.two_bit.metrics.total_cycles : 0;
    const predAcc = byId.two_bit ? byId.two_bit.metrics.direction_accuracy_pct : null;
    const predSpd = byId.two_bit ? byId.two_bit.metrics.speedup : null;

    const snap = this.l4RunData.cycles[this.l4CycleIdx] || this.l4RunData.cycles[0];
    const stages = snap.pipeline_stages || {};
    const hazNote = (snap.hazards_this_cycle || []).map((h) => h.description).join(" | ");

    // Plain-English interpretation dynamically generated from actual results
    let interp = "";
    if (predC < stallC) {
      interp = `On this 10-iteration counting loop, <strong>Two-Bit Branch Prediction</strong> finished in <strong>${predC} clock cycles</strong> versus <strong>${stallC} cycles</strong> when stalling (${predSpd}× speedup, ${predAcc}% direction accuracy) because it avoided waiting for every branch decision. Note that prediction is not guaranteed to be faster on every program—when branches are highly unpredictable, frequent flushes can erase the advantage.`;
    } else {
      interp = `On this workload, prediction (${predC} cycles) did not outperform stalling (${stallC} cycles), illustrating that misprediction recovery penalties can outweigh speculative gains.`;
    }

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 4 of 6 &middot; Core Concept</div>
          <h1 class="lesson-title">Wait, Guess or Restart?</h1>
          <div class="lesson-question">When a CPU reaches a branch, should it pause, keep going blindly, or guess?</div>
        </div>
        <div style="display:flex; gap:6px;">
          <button class="btn" id="btn-l4-inspect-sim">Inspect Run in Simulator</button>
          <button class="btn" id="btn-l4-inspect-bench">Open in Benchmark</button>
        </div>
      </div>

      <p class="explore-prose">
        All three strategies below run the <strong>exact same 10-iteration counting loop</strong> (<code>sum 1..10 = 55</code>) on the real CPU engine:
        (1) <strong>Stall</strong> pauses fetching (${this._g("pipeline stall", "The processor temporarily waits until a hazard clears.")});
        (2) <strong>Sequential Fetch with Flush</strong> keeps fetching straight ahead and discards wrong-path instructions (${this._g("pipeline flush", "Incorrectly fetched instructions are discarded.")}) whenever the branch jumps back;
        (3) <strong>Two-Bit Branch Prediction</strong> learns that the loop repeats and fetches the loop target speculatively.
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <span class="text-muted">Inspect strategy step-by-step:</span>
            <button class="btn btn-sm ${this.l4Strategy === "stall_until_resolution" ? "btn-primary" : ""}" data-l4s="stall_until_resolution">1. Stall (Wait)</button>
            <button class="btn btn-sm ${this.l4Strategy === "sequential_flush" ? "btn-primary" : ""}" data-l4s="sequential_flush">2. Sequential + Flush</button>
            <button class="btn btn-sm ${this.l4Strategy === "two_bit" ? "btn-primary" : ""}" data-l4s="two_bit">3. Two-Bit Prediction</button>
          </div>
          <div class="explore-controls-group">
            <button class="btn btn-sm" id="btn-l4-prev" ${this.l4CycleIdx === 0 ? "disabled" : ""}>Prev</button>
            <button class="btn btn-sm btn-primary" id="btn-l4-next" ${this.l4CycleIdx >= this.l4RunData.cycles.length - 1 ? "disabled" : ""}>Next Cycle</button>
            <span class="status-pill accent">Cycle ${snap.cycle} / ${this.l4RunData.cycles.length}</span>
          </div>
        </div>

        <div class="explore-pipeline-grid">
          ${["IF", "ID", "EX", "MEM", "WB"].map((k) => {
            const st = stages[k] || { state: "idle" };
            const stateLbl = (st.state || "idle").toUpperCase();
            const cls = st.state === "flushed" ? "state-flushed" : st.state === "stalled" ? "state-stalled" : st.instruction ? "active" : "";
            return `<div class="ex-stage ${cls}" data-st="${k}">
              <div class="ex-stage-num">${k} &middot; ${stateLbl}</div>
              <div class="ex-stage-body">${st.instruction ? `#${st.instruction.dynamic_id}: ${this._esc(st.instruction.asm)}` : (st.reason || stateLbl)}</div>
            </div>`;
          }).join("")}
        </div>
        <div class="narration-box">${hazNote ? this._esc(hazNote) : `Cycle ${snap.cycle}: Pipeline advancing normally under ${this._esc(this.l4Strategy)}.`}</div>
      </div>

      <div class="explore-stage-box">
        <h3 style="font-size:13.5px;">Real Side-by-Side Comparison (Identical Workload &amp; Settings)</h3>
        <canvas id="chart-l4-compare" class="chart-canvas"></canvas>
        <table class="tech-table">
          <thead><tr><th>Strategy</th><th>Clock Cycles</th><th>Waiting Cycles</th><th>Discarded Instrs</th><th>Prediction Accuracy</th><th>Speedup</th></tr></thead>
          <tbody>
            ${rows.map((r) => {
              const m = r.metrics;
              return `<tr class="${r.strategy === this.l4Strategy ? "changed-row" : ""}">
                <td><strong>${this._esc(r.strategy_name)}</strong></td>
                <td class="mono"><strong>${m.total_cycles}</strong></td>
                <td class="mono">${m.total_unique_stalled_cycles}</td>
                <td class="mono">${m.flushed_instructions}</td>
                <td class="mono">${m.direction_accuracy_pct !== null ? `${m.direction_accuracy_pct}%` : "N/A"}</td>
                <td class="mono">${m.speedup !== null ? `${m.speedup}×` : "1.0×"}</td>
              </tr>`;
            }).join("")}
          </tbody>
        </table>
        <div class="interpretation-box">${interp}</div>
      </div>`;

    MicroCharts.drawHorizontalBarChart(
      document.getElementById("chart-l4-compare"),
      rows.map((r) => r.strategy_name),
      rows.map((r) => r.metrics.total_cycles),
      { color: "#6C93B0", unit: " cyc" }
    );

    el.querySelectorAll("[data-l4s]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await this.loadLesson4Run(btn.getAttribute("data-l4s"));
        this.renderLesson4(el);
      });
    });
    document.getElementById("btn-l4-prev").addEventListener("click", () => { if (this.l4CycleIdx > 0) { this.l4CycleIdx--; this.renderLesson4(el); } });
    document.getElementById("btn-l4-next").addEventListener("click", () => { if (this.l4CycleIdx < this.l4RunData.cycles.length - 1) { this.l4CycleIdx++; this.renderLesson4(el); } });
    document.getElementById("btn-l4-inspect-sim").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        workloadId: "w08_simple_counting_loop",
        strategy: this.l4Strategy,
        runToCompletion: true,
        jumpCycle: snap.cycle,
        pane: "timing",
        label: `Lesson 4 — ${this.l4Strategy} on Counting Loop`,
      });
    });
    document.getElementById("btn-l4-inspect-bench").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        workspace: "benchmark",
        workloadId: "w08_simple_counting_loop",
        label: "Lesson 4 — Counting Loop Benchmark",
      });
    });
  },

  /* ==================== LESSON 5: CAN A PROCESSOR LEARN? ==================== */
  async loadLesson5() {
    const res = await BranchLabAPI.request("/api/explore/predictor-interactive", "POST", {
      strategy: this.l5Strategy,
      outcomes: this.l5Outcomes,
      initial_state: this.l5Strategy === "one_bit" ? 0 : 1,
    });
    if (res.ok) this.l5Data = res;
  },

  renderLesson5(el) {
    if (!this.l5Data) {
      el.innerHTML = `<p class="text-muted">Loading predictor...</p>`;
      return;
    }
    const d = this.l5Data;
    const np = d.next_prediction;
    const last = d.steps[d.steps.length - 1];

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 5 of 6</div>
          <h1 class="lesson-title">Can a Processor Learn?</h1>
          <div class="lesson-question">How does a CPU remember past branch outcomes to make better guesses?</div>
        </div>
        <button class="btn" id="btn-l5-inspect">Inspect in Engineering Mode</button>
      </div>

      <p class="explore-prose">
        <strong>Static predictors</strong> (Always Taken / Always Not Taken) never change their mind.
        <strong>Dynamic predictors</strong> learn from past outcomes. A <strong>one-bit predictor</strong> flips immediately on a single surprise,
        while a <strong>two-bit saturating counter</strong> requires <em>two</em> unexpected outcomes in a row before changing its prediction—making it far more resilient to occasional loop exits.
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <label class="field-inline">Predictor:
              <select id="sel-l5-strat">
                <option value="always_taken" ${this.l5Strategy === "always_taken" ? "selected" : ""}>Always Taken (Static)</option>
                <option value="always_not_taken" ${this.l5Strategy === "always_not_taken" ? "selected" : ""}>Always Not Taken (Static)</option>
                <option value="one_bit" ${this.l5Strategy === "one_bit" ? "selected" : ""}>One-Bit Dynamic Predictor</option>
                <option value="two_bit" ${this.l5Strategy === "two_bit" ? "selected" : ""}>Two-Bit Saturating Counter</option>
              </select>
            </label>
            <button class="btn btn-ghost btn-sm" id="btn-l5-reset">Reset Sequence</button>
          </div>
          <div class="explore-controls-group">
            <span class="text-muted">Feed next actual outcome:</span>
            <button class="btn btn-primary" id="btn-l5-taken">Taken (T)</button>
            <button class="btn" id="btn-l5-nottaken">Not Taken (N)</button>
            <button class="btn btn-sm btn-ghost" id="btn-l5-loop-demo" title="Append T, T, T, T, N">Try Loop (TTTTN)</button>
          </div>
        </div>

        <div class="summary-strip">
          <div class="summary-cell"><div class="lbl">Next Prediction (Before Reveal)</div><div class="val text-accent">${this._esc(np.label)}</div></div>
          <div class="summary-cell"><div class="lbl">Current State</div><div class="val">${this._esc(np.state)}</div></div>
          <div class="summary-cell"><div class="lbl">Last Outcome</div><div class="val">${last ? `${last.actual} (${last.correct ? "Correct" : "Wrong"})` : "—"}</div></div>
          <div class="summary-cell"><div class="lbl">Running Accuracy</div><div class="val">${d.accuracy_pct !== null ? `${d.accuracy_pct}%` : "N/A"}</div></div>
        </div>

        ${this.l5Strategy === "two_bit" ? `<svg id="svg-l5-fsm" viewBox="0 0 560 175" style="width:100%; max-width:660px; height:175px; background:var(--bg-app); border:1px solid var(--border);"></svg>` : ""}
        ${this.l5Strategy === "one_bit" ? `<svg id="svg-l5-fsm1" viewBox="0 0 560 155" style="width:100%; max-width:660px; height:155px; background:var(--bg-app); border:1px solid var(--border);"></svg>` : ""}

        <div style="max-height:190px; overflow-y:auto;">
          <table class="tech-table mono">
            <thead><tr><th>#</th><th>State Before</th><th>Predicted</th><th>Actual</th><th>Result</th><th>State After</th></tr></thead>
            <tbody>
              ${d.steps.slice().reverse().map((s) => `<tr class="${s.correct ? "" : "error-row"}"><td>${s.step}</td><td>${this._esc(s.state_before)}</td><td>${s.predicted}</td><td>${s.actual}</td><td><span class="status-pill ${s.correct ? "ok" : "err"}">${s.correct ? "CORRECT" : "WRONG"}</span></td><td>${this._esc(s.state_after)}</td></tr>`).join("") || `<tr><td colspan="6" class="text-muted">Click Taken (T) or Not Taken (N) above to observe real predictor state transitions.</td></tr>`}
            </tbody>
          </table>
        </div>

        <details class="expand-box">
          <summary>Advanced Predictors (Gshare, Local-History, Tournament)</summary>
          <div class="section-card-body">
            <p class="explore-prose" style="font-size:13px;">
              Modern CPUs also track patterns across multiple recent branches using a <strong>Global History Register (Gshare)</strong>,
              per-branch <strong>Local History Tables</strong>, or a <strong>Tournament</strong> meta-predictor that dynamically picks between local and global predictions.
              You can experiment with all of them in Engineering Mode → Predictors.
            </p>
          </div>
        </details>
      </div>`;

    if (this.l5Strategy === "two_bit") MicroCharts.renderTwoBitFSM(document.getElementById("svg-l5-fsm"), np.counter);
    if (this.l5Strategy === "one_bit") MicroCharts.renderOneBitFSM(document.getElementById("svg-l5-fsm1"), np.counter);

    document.getElementById("sel-l5-strat").addEventListener("change", async (e) => {
      this.l5Strategy = e.target.value;
      this.l5Outcomes = [];
      await this.loadLesson5();
      this.renderLesson5(el);
    });
    document.getElementById("btn-l5-taken").addEventListener("click", async () => { this.l5Outcomes.push("T"); await this.loadLesson5(); this.renderLesson5(el); });
    document.getElementById("btn-l5-nottaken").addEventListener("click", async () => { this.l5Outcomes.push("N"); await this.loadLesson5(); this.renderLesson5(el); });
    document.getElementById("btn-l5-loop-demo").addEventListener("click", async () => { this.l5Outcomes.push("T", "T", "T", "T", "N"); await this.loadLesson5(); this.renderLesson5(el); });
    document.getElementById("btn-l5-reset").addEventListener("click", async () => { this.l5Outcomes = []; await this.loadLesson5(); this.renderLesson5(el); });
    document.getElementById("btn-l5-inspect").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        workspace: "predictors",
        strategy: this.l5Strategy,
        sequence: this.l5Outcomes.length ? this.l5Outcomes.join("") : "TTTTNTTTTN",
      });
    });
  },

  /* ==================== LESSON 6: WHEN GUESSING BECOMES RISKY ==================== */
  async loadLesson6() {
    const res = await BranchLabAPI.request("/api/security-lab/run", "POST", {
      access_index: 10,
      synthetic_secret_value: this.l6Secret,
      mitigation: this.l6Mitigation,
    });
    if (res.ok) this.l6Data = res.experiment;
  },

  renderLesson6(el) {
    if (!this.l6Data) {
      el.innerHTML = `<p class="text-muted">Loading conceptual security experiment...</p>`;
      return;
    }
    const exp = this.l6Data;
    const cacheAfter = exp.cache_after || [];

    el.innerHTML = `
      <div class="lesson-header">
        <div>
          <div class="lesson-kicker">Lesson 6 of 6 &middot; Architecture &amp; Security</div>
          <h1 class="lesson-title">When Guessing Becomes Risky</h1>
          <div class="lesson-question">If a CPU cancels a wrong guess, can hidden side effects still remain?</div>
        </div>
        <button class="btn" id="btn-l6-inspect">Inspect in Engineering Mode</button>
      </div>

      <div class="disclaimer-note">
        <strong>Conceptual Educational Model:</strong> Uses fictional synthetic data inside a toy cache model. It does not access host memory or real processor secrets, and an ordinary 5-stage in-order pipeline does not reproduce real Spectre exploits.
      </div>

      <p class="explore-prose">
        When a processor speculatively executes past a security bounds check and discovers its guess was wrong, it rolls back all visible
        <strong>architectural state</strong> (registers remain 0). However, in processors with caches, speculative memory reads can still pull data into the
        <strong>microarchitectural cache</strong>. Because reading a cached line is much faster (synthetic <code>4 cycles</code>) than an uncached line (<code>120 cycles</code>),
        measuring timing can reveal which synthetic slot was touched—a conceptual <strong>timing side channel</strong>.
      </p>

      <div class="explore-stage-box">
        <div class="explore-controls">
          <div class="explore-controls-group">
            <span class="text-muted">Compare configuration:</span>
            <button class="btn btn-sm ${this.l6Mitigation === "none" ? "btn-primary" : ""}" data-l6m="none">Unmitigated Speculation</button>
            <button class="btn btn-sm ${this.l6Mitigation === "speculation_barrier" ? "btn-primary" : ""}" data-l6m="speculation_barrier">Speculation Barrier (LFENCE)</button>
            <button class="btn btn-sm ${this.l6Mitigation === "index_masking" ? "btn-primary" : ""}" data-l6m="index_masking">Branchless Index Masking</button>
          </div>
          <span class="status-pill ${exp.side_channel_observable ? "err" : "ok"}">
            ${exp.side_channel_observable ? "SYNTHETIC TIMING SIDE-CHANNEL OBSERVABLE" : "RESTRICTED SLOT NOT LEAKED"}
          </span>
        </div>

        <div class="compare-lane-grid">
          <div class="lane-card">
            <h4>Architectural State (After Rollback)</h4>
            <div class="mono">R_temp = <strong>${exp.architectural_after.R_temp}</strong> (Rolled Back: ${exp.architectural_after.architectural_rolled_back ? "Yes" : "No"})</div>
            <div class="text-muted" style="margin-top:4px; font-size:12.5px;">Visible program state never exposed the out-of-bounds synthetic value (${this.l6Secret}).</div>
          </div>
          <div class="lane-card">
            <h4>Microarchitectural Cache Footprint</h4>
            <div class="mono">Cached Probe Lines: <strong>${exp.inferred_slots.length ? exp.inferred_slots.map((s) => `Line ${s}`).join(", ") : "None (Clean)"}</strong></div>
            <div class="text-muted" style="margin-top:4px; font-size:12.5px;">Synthetic experiment latency: <strong>${exp.synthetic_total_cycles} cycles</strong> (${this._esc(exp.mitigation.name)}).</div>
          </div>
        </div>

        <div>
          <div class="text-muted" style="font-size:12px; margin-bottom:6px;">Simulated 16-Line Cache State After Branch Recovery (Red = Transiently Cached, 4 cyc hit vs 120 cyc miss):</div>
          <div class="cache-grid-16">
            ${cacheAfter.map((c) => {
              const cls = c.valid ? (c.loaded_by === "speculative" ? "cached-spec" : "cached-arch") : "";
              return `<div class="cache-slot ${cls}">
                <div>L${c.index}</div>
                <div style="font-size:10px; color:var(--text-secondary);">${c.valid ? "4 cyc" : "120 cyc"}</div>
              </div>`;
            }).join("")}
          </div>
        </div>

        <div class="interpretation-box">
          <strong>Takeaway:</strong> ${exp.side_channel_observable
            ? `Even though architectural rollback cleared <code>R_temp</code> back to <code>0</code>, Cache Line <strong>L${this.l6Secret}</strong> remained fast (4 cycles), leaking the fictional synthetic value. Switch to <strong>Speculation Barrier</strong> or <strong>Index Masking</strong> above to see how mitigations close the side channel at a latency cost.`
            : `With <strong>${this._esc(exp.mitigation.name)}</strong>, the restricted synthetic slot (${this.l6Secret}) never entered the cache, preventing the timing side channel at a modelled latency cost of +${exp.mitigation.extra_latency_cycles} cycles.`}
        </div>
      </div>`;

    el.querySelectorAll("[data-l6m]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        this.l6Mitigation = btn.getAttribute("data-l6m");
        await this.loadLesson6();
        this.renderLesson6(el);
      });
    });
    document.getElementById("btn-l6-inspect").addEventListener("click", () => {
      this.parentApp.inspectInEngineeringMode({
        workspace: "security",
        accessIndex: 10,
        secretVal: this.l6Secret,
        mitigation: this.l6Mitigation,
        step: 4,
      });
    });
  },
};

window.ExploreApp = ExploreApp;
