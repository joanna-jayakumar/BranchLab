"""PDF, CSV, and JSON report generation using genuine simulation & benchmark results."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

from config import APP_NAME, APP_VERSION


def _fmt_metric(val: Any, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val}{suffix}"


def export_trace_csv(trace_events: List[Dict[str, Any]]) -> str:
    """Serialize structured execution trace events to RFC-4180 CSV."""
    buf = io.StringIO()
    fields = [
        "cycle",
        "dynamic_id",
        "address_hex",
        "instruction_text",
        "stage",
        "event_type",
        "description",
        "predicted_outcome",
        "actual_outcome",
        "predicted_target",
        "actual_target",
        "register_change",
        "memory_change",
        "hazard_category",
        "recovery_action",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for ev in trace_events:
        writer.writerow(ev)
    return buf.getvalue()


def export_benchmark_csv(benchmark_data: Dict[str, Any]) -> str:
    """Serialize benchmark comparison table to CSV."""
    buf = io.StringIO()
    fields = [
        "strategy",
        "strategy_name",
        "verified",
        "total_cycles",
        "retired_instructions",
        "cpi",
        "ipc",
        "direction_accuracy_pct",
        "next_pc_accuracy_pct",
        "misprediction_rate_pct",
        "control_stall_cycles",
        "data_stall_cycles",
        "structural_stall_cycles",
        "total_unique_stalled_cycles",
        "flushed_instructions",
        "forwarding_events",
        "btb_hits",
        "btb_misses",
        "speedup",
        "cycle_reduction_pct",
        "total_memory_bits",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for row in benchmark_data.get("results", []):
        m = row.get("metrics", {})
        writer.writerow(
            {
                "strategy": row.get("strategy"),
                "strategy_name": row.get("strategy_name"),
                "verified": row.get("verified"),
                "total_cycles": m.get("total_cycles"),
                "retired_instructions": m.get("retired_instructions"),
                "cpi": m.get("cpi"),
                "ipc": m.get("ipc"),
                "direction_accuracy_pct": m.get("direction_accuracy_pct"),
                "next_pc_accuracy_pct": m.get("next_pc_accuracy_pct"),
                "misprediction_rate_pct": m.get("misprediction_rate_pct"),
                "control_stall_cycles": m.get("control_stall_cycles"),
                "data_stall_cycles": m.get("data_stall_cycles"),
                "structural_stall_cycles": m.get("structural_stall_cycles"),
                "total_unique_stalled_cycles": m.get("total_unique_stalled_cycles"),
                "flushed_instructions": m.get("flushed_instructions"),
                "forwarding_events": m.get("forwarding_events"),
                "btb_hits": m.get("btb_hits"),
                "btb_misses": m.get("btb_misses"),
                "speedup": m.get("speedup"),
                "cycle_reduction_pct": m.get("cycle_reduction_pct"),
                "total_memory_bits": row.get("total_memory_bits"),
            }
        )
    return buf.getvalue()


def export_json_payload(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, indent=2)


def generate_pdf_report(
    experiment_name: str,
    source_code: str,
    config: Dict[str, Any],
    metrics: Optional[Dict[str, Any]] = None,
    registers: Optional[List[Dict[str, Any]]] = None,
    benchmark_data: Optional[Dict[str, Any]] = None,
    trace_events: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """Generate a structured technical PDF report from actual simulation/benchmark results."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"BranchLab Report — {experiment_name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BLTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#1E2023"),
        spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "BLH2",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#2B4C65"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BLBody",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#22252A"),
    )
    code_style = ParagraphStyle(
        "BLCode",
        parent=styles["Code"],
        fontName="Courier",
        fontSize=7.5,
        leading=9.5,
        backColor=colors.HexColor("#F2F4F7"),
        leftIndent=4,
        rightIndent=4,
    )

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story: List[Any] = [
        Paragraph(APP_NAME, title_style),
        Paragraph(
            f"<b>Experiment:</b> {experiment_name} &nbsp;|&nbsp; "
            f"<b>Date:</b> {now_str} &nbsp;|&nbsp; <b>Version:</b> {APP_VERSION}",
            body_style,
        ),
        Spacer(1, 8),
    ]

    # 1. CPU Configuration
    story.append(Paragraph("1. CPU Architectural Configuration", h2_style))
    cfg_rows = [
        ["Parameter", "Value", "Parameter", "Value"],
        [
            "Branch Strategy",
            str(config.get("branch_strategy", "N/A")),
            "Branch Resolution Stage",
            str(config.get("branch_resolution_stage", "EX")),
        ],
        [
            "Forwarding Enabled",
            str(config.get("forwarding_enabled", True)),
            "Memory Architecture",
            str(config.get("memory_architecture", "harvard")),
        ],
        [
            "BHT / PHT Size",
            str(config.get("bht_size", 16)),
            "BTB Capacity / Policy",
            f"{config.get('btb_size', 8)} ({config.get('btb_replacement', 'lru').upper()})",
        ],
        [
            "GHR Width / LHT Size",
            f"{config.get('ghr_width', 4)} bits / {config.get('lht_size', 16)}",
            "Ideal BTB Mode",
            str(config.get("ideal_btb", False)),
        ],
    ]
    story.append(_styled_table(cfg_rows, col_widths=[4.2 * cm, 4.5 * cm, 4.2 * cm, 4.5 * cm]))

    # 2. Assembly Program
    story.append(Paragraph("2. Assembly Program", h2_style))
    trimmed_src = "\n".join(source_code.splitlines()[:60])
    story.append(Preformatted(trimmed_src, code_style))

    # 3. Performance Metrics (Single Run)
    if metrics:
        story.append(Paragraph("3. Verified Performance Metrics", h2_style))
        m_rows = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total Clock Cycles", _fmt_metric(metrics.get("total_cycles")), "Retired Instructions", _fmt_metric(metrics.get("retired_instructions"))],
            ["CPI (Cycles / Retired)", _fmt_metric(metrics.get("cpi")), "IPC (Retired / Cycles)", _fmt_metric(metrics.get("ipc"))],
            ["Fetched / Squashed", f"{metrics.get('fetched_instructions', 0)} / {metrics.get('squashed_instructions', 0)}", "Pipeline Utilization", _fmt_metric(metrics.get("pipeline_utilization_pct"), "%")],
            ["Conditional Branches (T/NT)", f"{metrics.get('conditional_branches', 0)} ({metrics.get('taken_branches', 0)}/{metrics.get('not_taken_branches', 0)})", "Unconditional Jumps", _fmt_metric(metrics.get("unconditional_branches"))],
            ["Direction Accuracy", _fmt_metric(metrics.get("direction_accuracy_pct"), "%"), "Next-PC Accuracy", _fmt_metric(metrics.get("next_pc_accuracy_pct"), "%")],
            ["Misprediction Rate", _fmt_metric(metrics.get("misprediction_rate_pct"), "%"), "Avg Recovery Penalty", _fmt_metric(metrics.get("avg_branch_recovery_penalty"), " cyc")],
            ["Control / Data / Structural Stalls", f"{metrics.get('control_stall_cycles', 0)} / {metrics.get('data_stall_cycles', 0)} / {metrics.get('structural_stall_cycles', 0)}", "Unique Stalled Cycles", _fmt_metric(metrics.get("total_unique_stalled_cycles"))],
            ["Forwarding Events", _fmt_metric(metrics.get("forwarding_events")), "BTB Hits / Misses", f"{metrics.get('btb_hits', 0)} / {metrics.get('btb_misses', 0)}"],
            ["BHT Aliasing Events", _fmt_metric(metrics.get("bht_aliasing_events")), "Predictor + BTB Storage", f"{metrics.get('total_predictor_bits', 0)} bits"],
        ]
        story.append(_styled_table(m_rows, col_widths=[5.0 * cm, 3.7 * cm, 5.0 * cm, 3.7 * cm]))

    # 4. Architectural Register Results (Non-zero)
    if registers:
        nonzero = [r for r in registers if r.get("unsigned", 0) != 0]
        story.append(Paragraph("4. Final Architectural Register State (Non-Zero Registers)", h2_style))
        if nonzero:
            reg_rows = [["Register", "Unsigned", "Signed", "Hexadecimal"]]
            for r in nonzero[:16]:
                reg_rows.append([r["name"], str(r["unsigned"]), str(r["signed"]), r["hex"]])
            story.append(_styled_table(reg_rows, col_widths=[3.0 * cm, 4.8 * cm, 4.8 * cm, 4.8 * cm]))
        else:
            story.append(Paragraph("All 32 general-purpose registers are zero.", body_style))

    # 5. Benchmark Comparison Table & Chart
    if benchmark_data and benchmark_data.get("results"):
        story.append(Paragraph("5. Multi-Strategy Benchmark Comparison", h2_style))
        b_rows = [["Strategy", "Cycles", "CPI", "Dir Acc%", "Flushes", "Speedup", "Verified"]]
        chart_labels: List[str] = []
        chart_cycles: List[int] = []
        for row in benchmark_data["results"]:
            m = row["metrics"]
            short_name = row["strategy"].replace("_", " ")[:18]
            chart_labels.append(short_name)
            chart_cycles.append(int(m.get("total_cycles") or 0))
            b_rows.append(
                [
                    row["strategy_name"][:28],
                    str(m.get("total_cycles")),
                    _fmt_metric(m.get("cpi")),
                    _fmt_metric(m.get("direction_accuracy_pct"), "%"),
                    str(m.get("flushed_instructions")),
                    _fmt_metric(m.get("speedup"), "x"),
                    "PASS" if row.get("verified") else "FAIL",
                ]
            )
        story.append(
            _styled_table(
                b_rows,
                col_widths=[5.6 * cm, 1.8 * cm, 1.8 * cm, 2.2 * cm, 1.8 * cm, 2.2 * cm, 2.0 * cm],
            )
        )
        story.append(Spacer(1, 8))
        story.append(_build_cycle_bar_chart(chart_labels, chart_cycles))

    # 6. Technical Execution Trace Excerpt
    if trace_events:
        story.append(Paragraph("6. Execution Trace Excerpt (First 20 Events)", h2_style))
        t_rows = [["Cyc", "Stage", "Event", "Instruction", "Details"]]
        for ev in trace_events[:20]:
            t_rows.append(
                [
                    str(ev.get("cycle", "")),
                    str(ev.get("stage", "")),
                    str(ev.get("event_type", "")),
                    str(ev.get("instruction_text", ""))[:22],
                    str(ev.get("description", ""))[:58],
                ]
            )
        story.append(_styled_table(t_rows, col_widths=[1.2 * cm, 1.4 * cm, 3.0 * cm, 3.8 * cm, 8.0 * cm]))

    # 7. Architectural Assumptions & Limitations
    story.append(Paragraph("7. Architectural Assumptions & Limitations", h2_style))
    assumptions = (
        "• Simplified single-issue, in-order 5-stage (IF/ID/EX/MEM/WB) 32-bit RISC-style CPU; not a commercial or full RISC-V processor.<br/>"
        "• 32-bit two's-complement wrapping arithmetic; R0 permanently hardwired to zero; little-endian word-aligned data memory.<br/>"
        "• Split-cycle register file (WB writes in first half, ID reads in second half).<br/>"
        "• Branch predictors and BTB update non-speculatively at branch resolution; flushed wrong-path branches never train predictors.<br/>"
        "• Sequential Fetch with Flush Recovery and Always Not Taken are logically equivalent under identical pipeline assumptions.<br/>"
        "• All metrics originate directly from actual cycle-by-cycle simulation; unavailable zero-denominator metrics are shown as N/A."
    )
    story.append(Paragraph(assumptions, body_style))

    doc.build(story)
    return buf.getvalue()


def _styled_table(rows: List[List[str]], col_widths: List[float]) -> Table:
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#292C30")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#F0F2F5")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B5BCC4")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8FA")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _build_cycle_bar_chart(labels: List[str], values: List[int]) -> Drawing:
    drawing = Drawing(490, 165)
    drawing.add(String(10, 150, "Total Simulated Clock Cycles by Branch Strategy", fontSize=9, fontName="Helvetica-Bold"))
    bc = VerticalBarChart()
    bc.x = 40
    bc.y = 32
    bc.height = 108
    bc.width = 430
    bc.data = [values]
    bc.bars[0].fillColor = colors.HexColor("#6C93B0")
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = max(values) * 1.15 if values and max(values) > 0 else 10
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.boxAnchor = "ne"
    bc.categoryAxis.labels.angle = 25
    bc.categoryAxis.labels.fontSize = 6.5
    drawing.add(bc)
    return drawing
