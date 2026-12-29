"""Render only aggregate fields from an already validated paired comparison."""

STYLE = """
* {box-sizing:border-box}
body {margin:0; background:#f4f5ef; color:#142d35; font:1rem/1.55 system-ui,sans-serif}
main {max-width:54rem; margin:auto; padding:clamp(1rem,4vw,3rem)}
header {border-top:5px solid #14645c; padding-top:1rem}
small {font-weight:700; letter-spacing:.09em; text-transform:uppercase}
h1 {font-size:clamp(1.8rem,5vw,3rem); line-height:1.15; margin:.6rem 0}
h2 {font-size:1.2rem; margin:1.5rem 0 .5rem}
strong {font-variant-numeric:tabular-nums}
aside {padding:.8rem 1rem; background:#ffebbd; color:#633d0a; font-weight:650}
.tiles {display:grid; grid-template-columns:repeat(3,1fr); gap:.6rem}
.tiles div {padding:.8rem; background:#fff; border-bottom:4px solid #14645c}
.tiles div:nth-child(2) {border-color:#87949c}
.tiles div:last-child {border-color:#b5572c}
.tiles strong {display:block; font-size:1.7rem}
table {width:100%; border-collapse:collapse; background:white}
td,th {text-align:right; padding:.65rem; border-bottom:1px solid #dbe1df;
       font-variant-numeric:tabular-nums; overflow-wrap:anywhere}
th:first-child {text-align:left}
footer {margin-top:1.6rem; border-top:1px solid #bccac8; padding-top:1rem}
@media(max-width:30rem) {
  td,th {padding:.4rem; font-size:.875rem}
  .tiles div {padding:.45rem}
}
"""


def _row(label, values):
    cells = "".join(f"<td>{v}</td>" for v in values)
    return f'<tr><th scope="row">{label}</th>{cells}</tr>'


def page(report, simulated):
    """Exclude all input strings, even the study ID and model name."""
    arms = [report["arms"][key] for key in ("baseline", "factory")]
    outcomes = {
        "pass": "Passes",
        "fail": "Failures",
        "timeout": "Timeouts",
        "error": "Errors",
    }
    rows = [
        _row("Attempts", [f"{a['attempts']:,}" for a in arms]),
        *(
            _row(label, [f"{a['outcomes'].get(key, 0):,}" for a in arms])
            for key, label in outcomes.items()
        ),
        _row("Pass rate", [f"{a['acceptance']:.2%}" for a in arms]),
        _row("Median time (ms)", [f"{a['median_ms']:,}" for a in arms]),
        _row("95th percentile (ms)", [f"{a['p95_ms']:,}" for a in arms]),
        _row(
            "Usage recorded", [f"{a['usage_observed']} / {a['attempts']}" for a in arms]
        ),
        _row(
            "Tokens per pass",
            [
                "Unknown"
                if a["tokens_per_pass"] is None
                else f"{a['tokens_per_pass']:,.1f}"
                for a in arms
            ],
        ),
    ]
    label = (
        "Simulated results · No live agent performance measured"
        if simulated
        else "Supplied observations · Origin unverified"
    )
    if report["plan_id"] is None:
        label += " · Legacy assignment unverified"
    wins, losses = report["factory_wins"], report["baseline_wins"]
    p = report["two_sided_task_sign_p"]
    probability = (
        "Unavailable (all tasks tied)"
        if p is None
        else ("&lt; 0.0001" if p < 0.0001 else f"{p:.4f}")
    )
    delta = 100 * report["paired_acceptance_gain"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'unsafe-inline'">
<title>Paired comparison</title><style>{STYLE}</style></head>
<body><main><header><small>Software Factory · Offline report</small>
<h1>Paired comparison</h1><aside>{label}</aside></header>
<h2>Factory outcomes across {report["distinct_tasks"]} distinct tasks</h2>
<div class="tiles">
<div><strong>{wins}</strong>Wins</div>
<div><strong>{report["ties"]}</strong>Ties</div>
<div><strong>{losses}</strong>Losses</div></div>
<p>Average pass rate difference (factory minus baseline)
<strong>{delta:+.2f} percentage points</strong>. Each task has equal weight.</p>
<h2>Attempt metrics</h2>
<table><thead><tr><th scope="col">Measure</th><th scope="col">Baseline</th>
<th scope="col">Factory</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p>Tokens per pass includes failed attempts. It is unknown when usage is
incomplete or no attempt passed.</p>
<h2>Uncertainty</h2>
<p>Two-sided exact sign test · p <strong>{probability}</strong>
across {wins + losses} non-tied tasks. Repeat attempts are grouped by task.
Small samples give limited evidence and related tasks can violate independence.</p>
<footer>Private aggregate report · No task details included</footer>
</main></body></html>"""
