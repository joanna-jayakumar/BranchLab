/* Scrollable, Zoomable, Filterable Pipeline Timing Diagram */

const TimingView = {
  cellWidth: 34,

  render(tableEl, timing, filterText, activeCycle, onSelectCycle) {
    if (!tableEl) return;
    if (!timing || !timing.rows || timing.rows.length === 0) {
      tableEl.innerHTML = `<tbody><tr><td class="text-muted" style="padding:12px;">Load and step a program to inspect cycle-by-cycle pipeline timing.</td></tr></tbody>`;
      return;
    }

    const maxC = timing.max_cycle || 0;
    const f = (filterText || "").trim().toLowerCase();
    const rows = f
      ? timing.rows.filter((r) => r.asm.toLowerCase().includes(f) || r.address_hex.toLowerCase().includes(f))
      : timing.rows;

    let head = `<thead><tr><th class="sticky-col">Dyn# / Instruction</th>`;
    for (let c = 1; c <= maxC; c++) {
      const hi = c === activeCycle ? `style="background:var(--accent);color:#111;"` : "";
      head += `<th data-cyc="${c}" style="min-width:${this.cellWidth}px;cursor:pointer;" ${hi}>C${c}</th>`;
    }
    head += `</tr></thead>`;

    let body = "<tbody>";
    for (const r of rows) {
      const cellMap = {};
      for (const cell of r.cells) {
        cellMap[cell.cycle] = cell;
      }
      const tag = r.flushed ? " [FLS]" : r.retired ? "" : "";
      body += `<tr><td class="sticky-col" title="${r.address_hex} (Line ${r.source_line}): ${r.asm}">#${r.dynamic_id} ${this._esc(r.asm)}${tag}</td>`;
      for (let c = 1; c <= maxC; c++) {
        const cell = cellMap[c];
        if (!cell) {
          body += `<td></td>`;
        } else {
          const specCls = cell.speculative ? " cell-spec" : "";
          body += `<td class="cell-${cell.state}${specCls}" title="Cycle ${c}: ${cell.state}${cell.speculative ? ' (Speculative)' : ''}">${cell.state}</td>`;
        }
      }
      body += `</tr>`;
    }
    body += "</tbody>";
    tableEl.innerHTML = head + body;

    tableEl.querySelectorAll("th[data-cyc]").forEach((th) => {
      th.addEventListener("click", () => {
        if (onSelectCycle) onSelectCycle(Number(th.getAttribute("data-cyc")));
      });
    });
  },

  _esc(s) {
    return String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  },
};
