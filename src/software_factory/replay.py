"""Print an offline example dashboard with synthetic tasks and no live services."""

from datetime import UTC, datetime, timedelta

from software_factory import dashboard, queue
from software_factory.runlog import Entry


def _events() -> list[Entry]:
    events = []
    at = datetime(2026, 1, 1, 9, tzinfo=UTC)
    worker = queue.MANAGED + "demo"
    stories = (
        (
            worker,
            1,
            "start plan build check review changes "
            "build check review publish pull-request",
        ),
        (worker, 2, "start plan needs-owner"),
        (worker, 3, "start plan build"),
        (queue.MANAGED + "replacement", 3, "start build check"),
    )
    for run, task, steps in stories:
        if events and run != events[-1].run:
            # The first worker disappears during the build, without a stop.
            at = events[-1].at + queue.LEASE
        for event in steps.split():
            why = ("missed-case: empty input",) if event == "changes" else ()
            events.append(Entry(at, run, event, task, why=why))
            at += timedelta(minutes=2)
    return events


def sample() -> str:
    events = _events()
    return dashboard.page(events, UTC, now=events[-1].at).replace(
        "<main>", "<main><p><strong>Simulated tasks · offline demo</strong></p>", 1
    )


if __name__ == "__main__":
    print(sample())
