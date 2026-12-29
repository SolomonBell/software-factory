"""The look of the dashboard page: its style, frame and shared pieces of HTML."""

from html import escape

NONE_YET = "None yet"

STYLE = """\
:root {
  color-scheme: light dark;
  --background: #ffffff;
  --text: #1f2933;
  --quiet: #52606d;
  --border: #d5dae1;
  --accent: #1d4ed8;
}

@media (prefers-color-scheme: dark) {
  :root {
    --background: #12161c;
    --text: #e6e9ee;
    --quiet: #a8b3c1;
    --border: #374151;
    --accent: #93c5fd;
  }
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  background: var(--background);
  color: var(--text);
  font: 1rem/1.5 system-ui, sans-serif;
}

main {
  max-width: 60rem;
  margin: 0 auto;
  padding: 1.5rem 1rem;
  overflow-wrap: anywhere;
}

h1 {
  margin: 0;
  line-height: 1.2;
}

h2 {
  margin: 2rem 0 0.5rem;
  font-size: 1.25rem;
}

p {
  margin: 0.5rem 0;
}

.quiet,
dt,
th {
  color: var(--quiet);
  font-size: 0.875rem;
}

.numbers {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr));
  gap: 0.75rem;
  margin: 1.5rem 0 0;
}

.numbers div {
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: 0.5rem;
}

dd {
  margin: 0;
}

.number {
  font-size: 1.5rem;
  font-weight: 600;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

th,
td {
  padding: 0.375rem 1rem 0.375rem 0;
  text-align: left;
  white-space: nowrap;
}

.scroll {
  overflow-x: auto;
}

.scroll th,
.scroll td {
  border-bottom: 1px solid var(--border);
}

.chart th:first-child {
  width: 1%;
}

.chart td {
  padding-right: 0;
}

/* A narrow column, so that the bars get the rest of the room. */
.chart .between {
  width: 1%;
  padding-right: 1rem;
}

.mistakes th,
.mistakes td {
  vertical-align: top;
}

.mistakes td:last-child {
  width: 100%;
  padding-right: 0;
  white-space: normal;
}

.day {
  display: flex;
  align-items: center;
}

.count {
  flex: none;
  min-width: 2.5rem;
}

.count.wide {
  min-width: 4.5rem;
}

.track {
  flex: 1;
}

.bar {
  display: block;
  height: 1rem;
  border-radius: 0 0.25rem 0.25rem 0;
  background: var(--accent);
}

details {
  border-top: 1px solid var(--border);
  margin-top: 0.75rem;
  padding: 0.5rem 0;
}

summary {
  color: var(--accent);
  cursor: pointer;
  font-weight: 600;
  padding: 0.375rem;
}

details details {
  margin-left: 0.75rem;
}

details ol {
  padding-left: 1.75rem;
  font-variant-numeric: tabular-nums;
}

:focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

/* Without this, the page is too wide for the narrowest phones. It must stay last,
   so that it wins over the rules above. */
@media (max-width: 30rem) {
  .chart thead th,
  .mistakes thead th {
    overflow-wrap: break-word;
    vertical-align: bottom;
    white-space: normal;
  }

  .chart th,
  .chart .between,
  .mistakes th,
  .mistakes td:not(:last-child) {
    padding-right: 0.5rem;
  }

  .chart .between {
    font-size: 0.875rem;
  }

  .day {
    flex-wrap: wrap;
  }

  .count.wide,
  .count.wide + .track {
    flex-basis: 100%;
  }
}
"""

HEAD = f"""\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" \
content="default-src 'none'; style-src 'unsafe-inline'">
<title>Factory dashboard</title>
<style>
{STYLE}</style>
</head>
<body>
<main>
<h1>Factory dashboard</h1>"""
FOOT = "</main>\n</body>\n</html>\n"

# Only for the page about every project, which has one more level of headings.
ALL_STYLE = """
h2 {
  font-size: 1.5rem;
}

h3 {
  margin: 1.5rem 0 0.5rem;
  font-size: 1.2rem;
}

h4 {
  margin: 1rem 0 0.5rem;
  font-size: 1rem;
}
"""
HEAD_OF_ALL = HEAD.replace("</style>", f"{ALL_STYLE}</style>")


def safe(value: object) -> str:
    """Text for the page. The log's values can have any type."""
    return escape(str(value))


def percent(part: int, whole: int) -> str:
    rounded = round(100 * part / whole)
    if 0 < part < whole:
        if rounded == 0:
            return "&lt;1%"
        if rounded == 100:
            return "&gt;99%"
    return f"{rounded}%"


def count_width(part: int, whole: int) -> int:
    """Reserve empty and full bars for exact endpoints at whole-percent resolution."""
    if part == 0 or part == whole:
        return 0 if part == 0 else 100
    return max(1, min(99, round(100 * part / whole)))


def number(label: str, value: object, note: str = "") -> str:
    below = f'<dd class="quiet">{note}</dd>' if note else ""
    return f'<div><dt>{label}</dt><dd class="number">{value}</dd>{below}</div>'


def share(label: str, part: int, whole: int, things: str) -> str:
    """A box with a percentage, and below it what it is a percentage of."""
    if not whole:
        return number(label, NONE_YET)
    return number(label, percent(part, whole), f"{part} of {whole} {things}")


def numbers(boxes: list[str]) -> str:
    return "\n".join(['<dl class="numbers">', *boxes, "</dl>"])


def quiet(text: str) -> str:
    return f'<p class="quiet">{text}</p>'


def table(names: tuple[str, ...], rows: list[str], kind: str = "") -> str:
    """A table with a header. kind is its class."""
    header = "".join(f'<th scope="col">{name}</th>' for name in names)
    start = f'<table class="{kind}">' if kind else "<table>"
    head = f"<thead><tr>{header}</tr></thead>"
    return "\n".join([start, head, "<tbody>", *rows, "</tbody>", "</table>"])


def bar_table(names: tuple[str, ...], rows: list[str]) -> str:
    return table(names, rows, "chart")


def bar_row(
    label: object,
    value: object,
    width: int,
    kind: str = "count",
    *,
    between: object | None = None,
) -> str:
    bar = f'<span class="bar" style="width: {width}%"></span>'
    middle = "" if between is None else f'<td class="between">{between}</td>'
    return (
        f'<tr><th scope="row">{label}</th>{middle}<td><div class="day">'
        f'<span class="{kind}">{value}</span><span class="track">{bar}</span>'
        "</div></td></tr>"
    )
