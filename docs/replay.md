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
- **In progress** shows task 3 restarting under a second run.
- **Pull request recorded** shows task 1 going through review, a missed
  case, another build and a second review.

The same controls appear on the ordinary dashboard, separately for each
project. Times use the dashboard timezone. Each task numbers its runs from
one. Raw run names and reviewer messages are omitted from histories.
The first review label is inferred from subsequent events and can be
ambiguous. A pull request event does not establish a merge.

Keep real dashboards private. Use this synthetic command for demonstrations.
