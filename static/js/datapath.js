/* Interactive SVG 5-Stage CPU Datapath Renderer */

const DatapathView = {
  render(svgEl, state, onInspect) {
    if (!svgEl) return;
    const stages = (state && state.pipeline_stages) || {};
    const ctrl = (state && state.control_signals) || {};
    const fwds = (state && state.forwarding_events) || [];
    const alu = (state && state.alu_info) || {};
    const pcHex = (state && state.pc_hex) || "0x00000000";

    const stClass = (st) => {
      if (!st) return "";
      if (st.state === "flushed") return "flushed";
      if (st.state === "stalled") return "stalled";
      if (st.state === "active" || st.state === "speculative") return "active";
      return "";
    };

    const stAsm = (st) => {
      if (!st) return "IDLE";
      if (st.instruction) return st.instruction.asm.slice(0, 17);
      if (st.state === "bubble") return "BUBBLE";
      if (st.state === "stalled") return "STALL";
      if (st.state === "flushed") return "FLUSH";
      return "IDLE";
    };

    const hasExMemFwd = fwds.some((f) => f.source_stage === "EX/MEM");
    const hasMemWbFwd = fwds.some((f) => f.source_stage === "MEM/WB");
    const hasRedirect = Boolean(ctrl.pc_redirect || ctrl.flush);
    const hasHazard = Boolean(ctrl.data_stall || ctrl.control_stall || ctrl.structural_stall || ctrl.flush);

    const blocks = [
      { id: "PC", x: 14, y: 74, w: 66, h: 52, title: "PC", sub: pcHex, cls: stClass(stages.IF), info: `PC = ${pcHex}` },
      { id: "IMEM", x: 96, y: 66, w: 86, h: 68, title: "IF / IMEM", sub: stAsm(stages.IF), cls: stClass(stages.IF), info: `IF: ${stAsm(stages.IF)}` },
      { id: "IFID", x: 196, y: 54, w: 18, h: 92, title: "IF/ID", sub: "", cls: stClass(stages.ID), vert: true, info: "IF/ID Pipeline Register" },
      { id: "ID", x: 228, y: 66, w: 96, h: 68, title: "ID / RegFile", sub: stAsm(stages.ID), cls: stClass(stages.ID), info: `ID: ${stAsm(stages.ID)}` },
      { id: "IDEX", x: 338, y: 54, w: 18, h: 92, title: "ID/EX", sub: "", cls: stClass(stages.EX), vert: true, info: "ID/EX Pipeline Register" },
      { id: "EX", x: 370, y: 66, w: 100, h: 68, title: "EX / ALU", sub: alu.active ? `${alu.opcode} -> ${alu.result_hex}` : stAsm(stages.EX), cls: stClass(stages.EX), info: alu.active ? `ALU: ${alu.opcode} (${alu.op_a_hex}, ${alu.op_b_hex}) = ${alu.result_hex}` : `EX: ${stAsm(stages.EX)}` },
      { id: "EXMEM", x: 484, y: 54, w: 18, h: 92, title: "EX/MEM", sub: "", cls: stClass(stages.MEM), vert: true, info: "EX/MEM Pipeline Register" },
      { id: "MEM", x: 516, y: 66, w: 96, h: 68, title: "MEM / DMEM", sub: stAsm(stages.MEM), cls: stClass(stages.MEM), info: `MEM: ${stAsm(stages.MEM)}` },
      { id: "MEMWB", x: 626, y: 54, w: 18, h: 92, title: "MEM/WB", sub: "", cls: stClass(stages.WB), vert: true, info: "MEM/WB Pipeline Register" },
      { id: "WB", x: 658, y: 66, w: 90, h: 68, title: "WB / Retire", sub: stAsm(stages.WB), cls: stClass(stages.WB), info: `WB: ${stAsm(stages.WB)}` },
      // Auxiliary units
      { id: "BP_BTB", x: 14, y: 12, w: 170, h: 32, title: "Predictor & BTB", sub: state && state.config ? `${state.config.branch_strategy} (${state.config.branch_resolution_stage})` : "—", cls: ctrl.branch_taken ? "active" : "", info: "Branch Predictor & BTB" },
      { id: "HAZARD", x: 228, y: 12, w: 170, h: 32, title: "Hazard Unit", sub: hasHazard ? (ctrl.flush ? "FLUSH" : ctrl.data_stall ? "DATA STALL" : ctrl.structural_stall ? "STRUCT STALL" : "CTRL STALL") : "CLEAR", cls: hasHazard ? (ctrl.flush ? "flushed" : "stalled") : "", info: "Hazard Detection Unit" },
      { id: "FWD", x: 430, y: 178, w: 182, h: 38, title: "Forwarding Unit", sub: fwds.length ? fwds.map((f) => `${f.source_stage}->${f.register}`).join(", ") : "INACTIVE", cls: fwds.length ? "active" : "", info: fwds.length ? `Forwarding: ${fwds.map((f) => `${f.source_stage} -> ${f.target_stage}.${f.operand} (${f.register})`).join("; ")}` : "Forwarding Unit Idle" },
    ];

    const wires = [
      { d: "M 80 100 L 96 100", cls: stages.IF && stages.IF.state === "active" ? "active" : "" },
      { d: "M 182 100 L 196 100", cls: stages.IF && stages.IF.state === "active" ? "active" : "" },
      { d: "M 214 100 L 228 100", cls: stages.ID && stages.ID.state === "active" ? "active" : "" },
      { d: "M 324 100 L 338 100", cls: stages.ID && stages.ID.state === "active" ? "active" : "" },
      { d: "M 356 100 L 370 100", cls: stages.EX && stages.EX.state === "active" ? "active" : "" },
      { d: "M 470 100 L 484 100", cls: stages.EX && stages.EX.state === "active" ? "active" : "" },
      { d: "M 502 100 L 516 100", cls: stages.MEM && stages.MEM.state === "active" ? "active" : "" },
      { d: "M 612 100 L 626 100", cls: stages.MEM && stages.MEM.state === "active" ? "active" : "" },
      { d: "M 644 100 L 658 100", cls: stages.WB && stages.WB.state === "active" ? "active" : "" },
      // WB -> RegFile writeback wire
      { d: "M 703 134 L 703 226 L 276 226 L 276 134", cls: ctrl.reg_write ? "active" : "" },
      // EX/MEM forwarding path
      { d: "M 493 146 L 493 178 M 450 178 L 420 178 L 420 134", cls: hasExMemFwd ? "forward" : "" },
      // MEM/WB forwarding path
      { d: "M 635 146 L 635 198 L 612 198", cls: hasMemWbFwd ? "forward" : "" },
      // PC Redirect / Branch Flush feedback wire
      { d: "M 420 66 L 420 28 L 47 28 L 47 74", cls: hasRedirect ? "redirect" : "" },
    ];

    let html = `<defs>
      <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#6C93B0"></path>
      </marker>
    </defs>`;

    for (const w of wires) {
      html += `<path d="${w.d}" class="dp-wire ${w.cls}" />`;
    }

    for (const b of blocks) {
      html += `<g class="dp-node" data-info="${this._esc(b.info)}">
        <rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" class="dp-box ${b.cls}" />`;
      if (b.vert) {
        const cx = b.x + b.w / 2;
        const cy = b.y + b.h / 2;
        html += `<text x="${cx}" y="${cy}" class="dp-sub" text-anchor="middle" transform="rotate(-90 ${cx} ${cy})">${b.title}</text>`;
      } else {
        html += `<text x="${b.x + 6}" y="${b.y + 15}" class="dp-label">${this._esc(b.title)}</text>`;
        html += `<text x="${b.x + 6}" y="${b.y + (b.h > 45 ? 36 : 26)}" class="dp-sub">${this._esc(b.sub)}</text>`;
      }
      html += `</g>`;
    }

    // Legend strip
    html += `<text x="14" y="238" class="dp-sub">Legend: Blue=Active | Green Dashed=Forwarding | Red=PC Redirect/Flush | Amber=Stall</text>`;
    svgEl.innerHTML = html;

    svgEl.querySelectorAll(".dp-node").forEach((node) => {
      node.addEventListener("click", () => {
        if (onInspect) onInspect(node.getAttribute("data-info") || "");
      });
    });
  },

  _esc(s) {
    return String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  },
};
