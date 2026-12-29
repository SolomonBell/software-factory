"""Print an offline example dashboard with synthetic tasks and no live services."""

from datetime import UTC, datetime, timedelta

from software_factory import dashboard
from software_factory.runlog import Entry


def sample() -> str:
    events = []
    start = datetime(2026, 1, 1, 9, tzinfo=UTC)
    stories = (
        (
            1,
            "start plan build check review changes "
            "build check review publish pull-request",
        ),
        (2, "start plan needs-owner"),
        (3, "start plan build"),
        (3, "start build check"),
    )
    for index, (task, steps) in enumerate(stories):
        for event in steps.split():
            why = ("missed-case: empty input",) if event == "changes" else ()
            at = start + timedelta(minutes=2 * len(events))
            events.append(Entry(at, str(index), event, task, why=why))
    return dashboard.page(events, UTC, now=events[-1].at).replace(
        "<main>", "<main><p><strong>Simulated tasks · offline demo</strong></p>", 1
    )


if __name__ == "__main__":
    print(sample())
