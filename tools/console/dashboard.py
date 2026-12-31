"""Local owner console for the home repository. No GitHub write credentials in HTML."""

import argparse
import base64
import json
import re
import subprocess
import sys
import threading
import time
import webbrowser
from collections import defaultdict
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from software_factory import projects, queue, runlog, schedule, task  # noqa: E402


def github(repo, endpoint, *, raw=False):
    """Only read the configured repository, never an address from the browser."""
    args = ["gh", "api", "--hostname", "github.com", "--method", "GET"]
    if raw:
        args += ["-H", "Accept: application/vnd.github.raw+json"]
    else:
        args += ["--paginate", "--slurp"]
    out = subprocess.run(
        [*args, f"repos/{repo}/{endpoint}"], capture_output=True, timeout=65, check=True
    ).stdout.decode()
    return out if raw else [item for page in json.loads(out) for item in page]


def phase(issue, history, events, now):
    latest = history[-1] if history else None
    if latest:
        try:
            queue.check_owner(events, latest.run, issue["number"], latest.project)
            last = next(e for e in reversed(events) if e.run == latest.run)
            if not queue.expired(last, now):
                return {
                    "start": 1,
                    "plan": 1,
                    "build": 2,
                    "check": 2,
                    "changes": 2,
                    "review": 3,
                    "publish": 3,
                }[latest.event]
        except queue.Stop:
            pass
    if latest and latest.event in runlog.RESULTS:
        return 5
    try:
        task.from_issue(issue)
    except task.NotReady:
        return 5
    unfinished = queue.since_last_result(history, issue["number"]) or []
    if sum(e.event == "start" for e in unfinished) >= queue.MAX_ATTEMPTS:
        return 5
    return 0


def snapshot(repo, items, pulls, log, now, settings):
    events = [runlog._parse(line) for line in log.splitlines() if line.strip()]
    history = defaultdict(list)
    activity = []
    zone = settings.timezone
    for entry in events:
        if entry.project and entry.project.lower() != repo.lower():
            continue
        if entry.task:
            history[entry.task].append(entry)
            activity.append(
                [entry.event, entry.task, entry.at.astimezone(zone).isoformat()]
            )
    tasks = []
    pauses = []
    links = {}
    merged = []

    def add(number, title, status, sub, body, note, link):
        key = len(tasks)
        tasks.append([key, title, status, sub, body, note, number, link])

    for p in sorted(pulls, key=lambda x: x["number"], reverse=True):
        branch = queue.branch_of(p)
        match = re.fullmatch(r"claude/factory-([1-9][0-9]*)", branch or "")
        num = int(match[1]) if match else None
        if p["state"] == "open":
            if num:
                links[num] = p
            else:
                add(
                    p["number"],
                    p["title"],
                    7 if p["draft"] else 4,
                    "Repository PR",
                    "",
                    "Check the diff and CI on GitHub.",
                    "pull",
                )
        elif match and p.get("merged_at"):
            merged.append((datetime.fromisoformat(p["merged_at"]), p, num))
    for issue in items:
        if "pull_request" in issue or issue["state"] != "open":
            continue
        n = issue["number"]
        try:
            queue._check_pause([issue], now, settings)
        except queue.Stop:
            pauses.append(n)
            continue
        tags = {label["name"] for label in issue["labels"]}
        if "pause" in tags:
            continue
        if n in links:
            continue
        if issue["author_association"] != "OWNER":
            continue
        if not tags.intersection({"ready", "needs-owner", "idea"}) and not history[n]:
            status = 7
        else:
            status = phase(issue, history[n], events, now)
        last = history[n][-1].event if history[n] else "No recorded events"
        sub = {
            0: "Ready label",
            5: "Check scope or eligibility",
            7: "Awaiting ready label",
        }
        add(
            n,
            issue["title"],
            status,
            sub.get(status, last),
            issue["body"] or "",
            f"Latest factory event: {last}",
            "issues",
        )
    for n, p in links.items():
        add(
            p["number"],
            p["title"],
            7 if p["draft"] else 4,
            f"Issue #{n}",
            "",
            "Check the diff and CI on GitHub.",
            "pull",
        )
    for at, p, n in sorted(merged, key=lambda x: x[0], reverse=True):
        add(
            p["number"],
            p["title"],
            6,
            f"Issue #{n} · {at.astimezone(zone):%b %d}",
            "",
            "Merged " + at.astimezone(zone).strftime("%b %d, %Y at %H:%M %Z"),
            "pull",
        )
    tasks.sort(key=lambda t: {5: 0, 4: 1, 3: 2, 2: 3, 1: 4, 0: 5, 7: 6, 6: 7}[t[2]])
    return dict(
        repo=repo,
        tasks=tasks,
        pauses=pauses,
        activity=activity[::-1],
        slots=settings.tasks_at_once,
        updated=now.isoformat(),
    )


def public(repo, endpoint, *, raw=False):
    """Read public data without tokens or a Git checkout."""
    if raw:
        url = f"https://raw.githubusercontent.com/{repo}/{runlog.BRANCH}/{runlog.FILENAME}"
        with urlopen(url, timeout=30) as response:
            return response.read().decode()
    rows = []
    for page_number in range(1, 101):
        url = f"https://api.github.com/repos/{repo}/{endpoint}&page={page_number}"
        with urlopen(url, timeout=30) as response:
            group = json.load(response)
        rows.extend(group)
        if len(group) < 100:
            return rows
    raise ValueError("Too many pages")


def collect(read=public):
    repo = next(p.name for p in projects.load(ROOT) or [] if p.home)
    issues = read(repo, "issues?state=open&per_page=100")
    pulls = read(repo, "pulls?state=all&per_page=100")
    log = read(repo, f"contents/{runlog.FILENAME}?ref={runlog.BRANCH}", raw=True)
    return snapshot(repo, issues, pulls, log, datetime.now(UTC), schedule.load(ROOT))


def render(data=None):
    def encoded(name):
        return base64.b64encode((HERE / name).read_bytes()).decode()

    template = (HERE / "index.html").read_text()
    # Encode the payload as data so even a literal closing script tag is safe.
    payload = base64.b64encode(json.dumps(data).encode()).decode()
    return (
        template.replace("FONTDATA", encoded("inter.woff2"))
        .replace("LOGODATA", encoded("logo.jpg"))
        .replace("ICONSJSON", (HERE / "icons.json").read_text())
        .replace("SNAPSHOT", payload)
        + (HERE / "notices.html").read_text()
    ).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        if self.path != "/":
            self.send_error(404)
            return
        try:
            page = self.server.page()
        except Exception as error:
            print("Refresh failed:", type(error).__name__, file=sys.stderr)
            self.send_error(503, "Cannot read GitHub. Check connectivity or try --gh.")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; "
            "font-src data:; img-src data:; frame-ancestors 'none'; base-uri 'none'; "
            "form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gh", action="store_true", help="use authenticated GitHub CLI reads"
    )
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--port", type=int, default=4173)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    lock = threading.Lock()
    cached = None
    until = 0

    def page():
        nonlocal cached, until
        with lock:
            if cached is None or time.monotonic() >= until:
                cached = render(
                    None if args.demo else collect(github if args.gh else public)
                )
                until = time.monotonic() + 15
            return cached

    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.page = page
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()
