/* Offline HTML5 Canvas Charts (Vertical & Horizontal) & Enlarged SVG Predictor FSMs */

const MicroCharts = {
  drawBarChart(canvas, labels, values, opts = {}) {
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth || 520;
    const h = canvas.clientHeight || 240;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const style = getComputedStyle(document.documentElement);
    const bg = style.getPropertyValue("--bg-app").trim() || "#191B1E";
    const text = style.getPropertyValue("--text-primary").trim() || "#DADDE1";
    const muted = style.getPropertyValue("--text-secondary").trim() || "#9CA3AD";
    const grid = style.getPropertyValue("--border").trim() || "#363A40";
    const defaultBar = opts.color || style.getPropertyValue("--accent").trim() || "#6C93B0";

    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    if (!labels || labels.length === 0) {
      ctx.fillStyle = muted;
      ctx.font = "12px Segoe UI, sans-serif";
      ctx.fillText("No data yet. Run experiment to populate chart.", 16, h / 2);
      return;
    }

    const padL = 52, padR = 14, padT = 20, padB = 46;
    const plotW = Math.max(10, w - padL - padR);
    const plotH = Math.max(10, h - padT - padB);
    const maxVal = opts.maxVal || Math.max(1, ...values.map((v) => Number(v) || 0)) * 1.15;

    ctx.strokeStyle = grid;
    ctx.lineWidth = 1;
    ctx.fillStyle = muted;
    ctx.font = "10.5px Consolas, monospace";
    for (let i = 0; i <= 4; i++) {
      const y = padT + plotH - (plotH * i) / 4;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(w - padR, y);
      ctx.stroke();
      const valLbl = ((maxVal * i) / 4).toFixed(opts.decimals || 0);
      ctx.fillText(valLbl, 6, y + 3);
    }

    const gap = Math.max(4, plotW * 0.02);
    const barW = Math.max(8, (plotW - gap * (labels.length + 1)) / labels.length);

    labels.forEach((lbl, idx) => {
      const raw = values[idx];
      const v = raw === null || raw === undefined ? 0 : Number(raw);
      const bh = (v / maxVal) * plotH;
      const x = padL + gap + idx * (barW + gap);
      const y = padT + plotH - bh;

      ctx.fillStyle = Array.isArray(opts.colors) ? (opts.colors[idx] || defaultBar) : defaultBar;
      ctx.fillRect(x, y, barW, bh);

      if (barW >= 24 || v < maxVal * 0.25) {
        ctx.fillStyle = text;
        ctx.font = "10px Consolas, monospace";
        const valText = raw === null || raw === undefined ? "N/A" : `${v}${opts.unit || ""}`;
        ctx.fillText(valText, x + 1, Math.max(12, y - 4));
      }

      ctx.fillStyle = muted;
      ctx.font = "10px Consolas, monospace";
      ctx.textAlign = "center";
      ctx.fillText(String(lbl), x + barW / 2, padT + plotH + 16);
      ctx.textAlign = "left";
    });
  },

  drawHorizontalBarChart(canvas, labels, values, opts = {}) {
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const rowH = 26;
    const minH = Math.max(210, (labels ? labels.length : 1) * rowH + 38);
    canvas.style.height = `${minH}px`;
    const w = canvas.clientWidth || 640;
    const h = minH;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const style = getComputedStyle(document.documentElement);
    const bg = style.getPropertyValue("--bg-app").trim() || "#191B1E";
    const text = style.getPropertyValue("--text-primary").trim() || "#DADDE1";
    const muted = style.getPropertyValue("--text-secondary").trim() || "#9CA3AD";
    const grid = style.getPropertyValue("--border").trim() || "#363A40";
    const defaultBar = opts.color || style.getPropertyValue("--accent").trim() || "#6C93B0";

    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    if (!labels || labels.length === 0) {
      ctx.fillStyle = muted;
      ctx.font = "12.5px Segoe UI, sans-serif";
      ctx.fillText("Run benchmark to populate comparison chart.", 16, h / 2);
      return;
    }

    const padL = Math.min(235, Math.max(155, Math.floor(w * 0.32)));
    const padR = 64;
    const padT = 14;
    const padB = 24;
    const plotW = Math.max(60, w - padL - padR);
    const plotH = h - padT - padB;
    const maxVal = opts.maxVal || Math.max(1, ...values.map((v) => Number(v) || 0)) * 1.15;

    // Vertical grid lines
    ctx.strokeStyle = grid;
    ctx.lineWidth = 1;
    ctx.fillStyle = muted;
    ctx.font = "10.5px Consolas, monospace";
    for (let i = 0; i <= 4; i++) {
      const x = padL + (plotW * i) / 4;
      ctx.beginPath();
      ctx.moveTo(x, padT);
      ctx.lineTo(x, padT + plotH);
      ctx.stroke();
      const vLbl = ((maxVal * i) / 4).toFixed(opts.decimals || 0);
      ctx.fillText(`${vLbl}${opts.unit || ""}`, x - 8, padT + plotH + 15);
    }

    const slotH = plotH / labels.length;
    const barH = Math.max(11, Math.min(18, slotH - 7));

    labels.forEach((lbl, idx) => {
      const raw = values[idx];
      const v = raw === null || raw === undefined ? 0 : Number(raw);
      const y = padT + idx * slotH + (slotH - barH) / 2;
      const bw = raw === null || raw === undefined ? 0 : Math.max(2, (v / maxVal) * plotW);

      // Readable full strategy name on left
      ctx.fillStyle = text;
      ctx.font = "11.5px Segoe UI, sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(String(lbl), padL - 10, y + barH - 3);

      // Bar
      ctx.fillStyle = Array.isArray(opts.colors) ? (opts.colors[idx] || defaultBar) : defaultBar;
      ctx.fillRect(padL, y, bw, barH);

      // Value label on right
      ctx.fillStyle = raw === null || raw === undefined ? muted : text;
      ctx.font = "11px Consolas, monospace";
      ctx.textAlign = "left";
      const valText = raw === null || raw === undefined ? "N/A" : `${v}${opts.unit || ""}`;
      ctx.fillText(valText, padL + bw + 7, y + barH - 3);
    });
  },

  renderTwoBitFSM(svgEl, activeCounter = null) {
    if (!svgEl) return;
    svgEl.setAttribute("viewBox", "0 0 560 175");
    const states = [
      { id: 0, x: 95, label: "00", name: "Strongly NT" },
      { id: 1, x: 220, label: "01", name: "Weakly NT" },
      { id: 2, x: 345, label: "10", name: "Weakly Taken" },
      { id: 3, x: 470, label: "11", name: "Strongly Taken" },
    ];
    let html = `<defs>
      <marker id="fsm-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#9CA3AD"></path>
      </marker>
    </defs>
    <text x="14" y="18" class="dp-label">Two-Bit Saturating Counter State Machine (with saturation self-loops)</text>
    <rect x="44" y="138" width="228" height="24" fill="none" stroke="var(--border)" stroke-dasharray="3 2" />
    <text x="158" y="154" class="dp-sub" text-anchor="middle">Predicts NOT TAKEN (00, 01)</text>
    <rect x="292" y="138" width="228" height="24" fill="none" stroke="var(--accent)" stroke-dasharray="3 2" />
    <text x="406" y="154" class="dp-sub" text-anchor="middle">Predicts TAKEN (10, 11)</text>`;

    // Saturation self-loop on 00 (SNT) for Not Taken (N)
    html += `<path d="M 52 72 C 18 52, 18 112, 52 92" class="dp-wire" marker-end="url(#fsm-arr)" />
             <text x="20" y="85" class="dp-label" text-anchor="middle">N</text>`;

    // Saturation self-loop on 11 (ST) for Taken (T)
    html += `<path d="M 513 72 C 547 52, 547 112, 513 92" class="dp-wire" marker-end="url(#fsm-arr)" />
             <text x="544" y="85" class="dp-label" text-anchor="middle">T</text>`;

    // Transition arcs between adjacent states
    for (let i = 0; i < 3; i++) {
      const x1 = states[i].x + 42;
      const x2 = states[i + 1].x - 42;
      const mid = (x1 + x2) / 2;
      html += `<path d="M ${x1} 68 Q ${mid} 42 ${x2} 68" class="dp-wire" marker-end="url(#fsm-arr)" />
               <text x="${mid}" y="49" class="dp-label" text-anchor="middle">T</text>`;
      html += `<path d="M ${x2} 98 Q ${mid} 124 ${x1} 98" class="dp-wire" marker-end="url(#fsm-arr)" />
               <text x="${mid}" y="122" class="dp-label" text-anchor="middle">N</text>`;
    }

    for (const s of states) {
      const cls = activeCounter === s.id ? "active" : "";
      html += `<rect x="${s.x - 42}" y="60" width="84" height="46" rx="3" class="dp-box ${cls}" />
               <text x="${s.x}" y="79" class="dp-label" text-anchor="middle">${s.label}</text>
               <text x="${s.x}" y="95" class="dp-sub" text-anchor="middle">${s.name}</text>`;
    }
    svgEl.innerHTML = html;
  },

  renderOneBitFSM(svgEl, activeCounter = null) {
    if (!svgEl) return;
    svgEl.setAttribute("viewBox", "0 0 560 155");
    const states = [
      { id: 0, x: 175, label: "0", name: "Predict Not Taken" },
      { id: 1, x: 385, label: "1", name: "Predict Taken" },
    ];
    let html = `<defs>
      <marker id="fsm-arr1" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#9CA3AD"></path>
      </marker>
    </defs>
    <text x="14" y="18" class="dp-label">One-Bit Dynamic Predictor State Machine (flips on every misprediction)</text>
    <path d="M 118 68 C 76 48, 76 112, 118 92" class="dp-wire" marker-end="url(#fsm-arr1)" />
    <text x="80" y="84" class="dp-label" text-anchor="middle">N</text>
    <path d="M 442 68 C 484 48, 484 112, 442 92" class="dp-wire" marker-end="url(#fsm-arr1)" />
    <text x="480" y="84" class="dp-label" text-anchor="middle">T</text>
    <path d="M 232 68 Q 280 38 328 68" class="dp-wire" marker-end="url(#fsm-arr1)" />
    <text x="280" y="46" class="dp-label" text-anchor="middle">T</text>
    <path d="M 328 96 Q 280 126 232 96" class="dp-wire" marker-end="url(#fsm-arr1)" />
    <text x="280" y="124" class="dp-label" text-anchor="middle">N</text>`;

    for (const s of states) {
      const cls = activeCounter === s.id ? "active" : "";
      html += `<rect x="${s.x - 56}" y="58" width="112" height="48" rx="3" class="dp-box ${cls}" />
               <text x="${s.x}" y="78" class="dp-label" text-anchor="middle">State ${s.label}</text>
               <text x="${s.x}" y="94" class="dp-sub" text-anchor="middle">${s.name}</text>`;
    }
    svgEl.innerHTML = html;
  },
};
