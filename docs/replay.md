# Inspect a task without credentials

Install the package from a trusted copy. Run this from a terminal.

```sh
python -m software_factory.replay > demo.html
```

Open demo.html locally. It contains three simulated tasks. The command uses
no model, account, remote repository or internet connection. The dashboard
works without JavaScript.

Below the Tasks table, expand **Explore task histories**. Press Tab to reach
a disclosure control and Enter or Space to open it. Explore these cases.

- **Needs attention** shows task 2 going back to the owner at planning.
- **In progress** shows task 3 restarting under a second run. The first
  supervised worker handled tasks 1 and 2, then disappeared during task 3’s
  build at 09:32 UTC. With no heartbeat or stop, its claim expires 15 minutes
  later. The replacement starts at 09:47 UTC and repeats the build. The queue
  snapshot shows the replacement’s deadline after its check.
- **Pull request recorded** shows task 1 going through review, a missed
  case, another build and a second review.

The same controls appear on the ordinary dashboard, separately for each
project. Times use the dashboard timezone. Each task numbers its runs from
one. Raw run names and reviewer messages are omitted from histories.
The first review label is inferred from subsequent events and can be
ambiguous. A pull request event does not establish a merge.

Keep real dashboards private. Use this synthetic command for demonstrations.

## Read the queue snapshot

The demo freezes time at the last synthetic event. A real dashboard reports the
shared queue at generation time, even when the task list covers one project.
An active claim reserves work. A heartbeat shows the supervisor renewed it,
without proving the worker made progress. An expired claim lets another run
take eligible work under the [recovery rules](recovery.md). A recorded stop
releases the claim immediately. An unfinished task stays in progress in the
history until it has a result. Regenerate the page for a fresh snapshot.
