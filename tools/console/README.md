# Software Factory local console

Run the following from the repository root with Python 3.11 or newer.

```sh
python3 tools/console/dashboard.py
```

The browser opens http://127.0.0.1:4173/ on your machine. The first load can take a little time while the app reads GitHub. Stop the server with Control-C. No installation or API key is needed for the public repository. If you hit a GitHub read limit, use `--gh` with an authenticated GitHub CLI. Choose `--port 4180` if the default port is busy.

## Using the dashboard

- Select a stage to filter the queue. Search by title or number. Open a row to see the task timeline and links to the relevant GitHub issue or pull request.
- Use Refresh to fetch current data. Results are cached for 15 seconds. The time shown is the snapshot time. No worker is started by opening this page.
- New task and Pause queue open the appropriate GitHub forms. Review and submit there, then refresh. Only add the ready label when the factory may start. To resume, follow the active pause links and close those issues. Pull request review and merging remain in GitHub.
- Try demo switches to a synthetic workspace where you can test the controls, including a simulated merge. Back to repository discards demo changes. Use `python3 tools/console/dashboard.py --demo` for an entirely offline session.

## What the counts mean

This view covers the home repository in projects.toml. The shared log is filtered to this project. The queue shows owner issues and open PRs, with an issue and its matching factory PR grouped together. The slots reflect recent claims, not proof that a process is still alive. Pending work can still wait on scheduling, pauses or other coordinator checks. The merged count includes merged, same-repository claude/factory-N pull requests, including those predating the log. It is distinct from the count of logged tasks. All dates in the activity list use the browser's local timezone.

## Development

From a development checkout, run `python3 -m pytest tests/test_owner_console.py`.
The console uses the Software Factory image from solomonbell.com. Inter and
Lucide license notices are included in the generated page.
