# Machine learning experiments

A machine learning model is a program that learns from examples. The factory can search for the
best one: it tries many models and settings, records every result and compares the best ones.
**You pick the winner.**

Two whole searches were done, with small models and real public data:
[reading handwritten digits](../examples/digits/README.md) and
[guessing the alcohol of a wine](../examples/wine/README.md). Both ran on a rented Linux computer.
It was never tried with a real project, on a graphics card or on a Mac.

## A first look

[Install the factory](using-it.md#working-on-the-factory-itself). Then look at the plan of the
digits example, in the main folder of this repo:

```sh
factory experiment plan examples/digits/experiment
```

It trains nothing. It starts like this, and then lists every try:

```text
Goal: Read a handwritten digit from a small picture
Score: percent of digits read correctly, higher is better
To try: 23 choices of settings, 5 times each, so 115 trainings
Time: at most 0.5 hours for all of them together
```

To do the whole search, with about 3 minutes of training, follow
[the steps of the example](../examples/digits/README.md#do-it-yourself).

## How it goes

1. **Plan.** Type `/run-experiments` in Claude Code and say what the model should predict. Claude
   writes down what may be tried and for how many hours. You approve that.
2. **Build.** The factory writes the programs that train and test the models.
3. **Train.** One command does all trainings on the list. It doesn't need Claude.
4. **Repeat.** Claude adds new tries near the best ones, but only inside the plan.
5. **Compare.** The best three get a final test on data that was kept aside. You get one page
   that compares them and says what was never tried.

There is no record yet that somebody typed `/run-experiments`. Both searches used the commands below.

## The files

Each experiment has a folder, such as `experiments/height`:

| File | What it is | Who changes it |
| --- | --- | --- |
| `plan.toml` | The goal, the time limit and everything that may be tried | Only with your OK |
| `tries.toml` | The list of what to try | Claude, inside the plan |
| `results.jsonl` | One line for each training, also failed ones | The program |
| `comparison.md` | The page that helps you decide | Claude, with what `compare` prints |
| `models/` | The best models. They stay on the computer that made them | The program |

A plan looks like this:

```toml
goal = "Guess a person's height from their shoe size"
score = "average error in cm"
better = "lower"              # or "higher"
hours = 5                     # for all trainings together
minutes_per_training = 20     # optional: a slower one counts as failed
repeats = 3                   # train each choice this many times, to see what is luck
train = "python train.py"
test = "python test.py"
data = ["data/train.csv"]
test_data = ["data/test.csv"] # kept aside for the end

[space]                       # everything that may be tried
model = ["line", "forest"]
trees = { from = 10, to = 500 }
```

And the list of tries. A list of values means that each one is tried:

```toml
[[try]]
name = "simple"
why = "The simplest model, to have something to beat"
settings = { model = "line" }
simple = true                 # optional: the simple guess, see below

[[try]]
name = "forests"
why = "They can learn steps"
settings = { model = "forest", trees = [10, 50, 200] }
```

**The simple guess** is a very simple model that the others have to beat, such as one that always
says the average. Mark one entry with `simple = true`, with only one value for each setting. The
page then always shows it, and says how much better the first model is. It also gets the final
test, so set the mark before that. The mark was only tried in tests and with made-up data.

## The commands

For the experiment above:

```sh
factory experiment plan experiments/height      # check the plan and guess the time
factory experiment run experiments/height       # do every training that has no result yet
factory experiment compare experiments/height   # show the best models side by side
factory experiment final experiments/height     # test the best ones on the kept-aside data
```

- **Commit your code first.** `run` refuses code that isn't committed.
- **You can stop `run` with Ctrl-C.** Start it again and it goes on. Only the training that was
  cut off starts over.
- **A failed training isn't repeated,** unless you add `--again` to `run`. It uses up hours too.
- **`final` ends the training.** After it, `run` refuses to train with this data, because the
  final score would no longer be fair. To search on, keep new data aside.
- **If the data changes, everything is trained again.** The hours used so far still count.
- **A Mac must stay awake.** `caffeinate -i factory experiment run experiments/height` should do
  that while the lid is open. Nobody has tried it yet.

Keep the input files unchanged while a command runs. The factory fingerprints
the data at startup and checks filenames, file identities, sizes and timestamps
before and after each training or test. If a check fails after a command, its
score is discarded and the failed attempt is recorded. Training time still
counts. Restore the original inputs before retrying with `run --again` or
`final`. These checks cannot detect every temporary change or replace an
immutable data snapshot.

Keep saved model files unchanged. New trainings store a local fingerprint of
file names and contents beside each model. Use regular files and directories
inside the model folder. Before selecting models for testing and on each retry,
the factory checks the pending models. It also reads each model again before
and after its test. Allow time for these reads on large models. A changed
model stops the batch. If the test changed its own model, its score is
discarded. Earlier completed scores stay saved.

Before testing starts, use `run` to
rebuild changed or missing finalists. Afterward, restore the original files
and their markers from backup before retrying. Older markers identify the
training record only and cannot detect file changes. These checks do not
detect edits undone between checks or deliberate marker replacement.

Before the first final test, the factory saves the entire selection in one
replacement of `results.jsonl`. Keep that file free of symbolic and hard links
and on the same filesystem as `models/`. If preparation fails, no test starts.
Once saved, the selection stays fixed. Run `final` again to finish pending tests.
Do not remove start records or reopen training after a test may have begun.
An older interrupted run may have recorded only part of its selection. Check
that history against the original plan before relying on the comparison.
The factory cannot infer missing finalists from those records.

## How long will it take?

Once some trainings are done, `plan` ends with a rough guess. After 25 of the 115 trainings of the digits
example, it said:

```text
Rough guess: the 90 trainings that are left take about 1.6 minutes.
  Based on 25 finished trainings on the same data: 1 second on average, the shortest 0.9 seconds, the longest 1.3 seconds.
  Other settings can take much longer.
  It fits: 29.6 minutes of the plan's 30 minutes are left.
```

The other 90 trainings really took 2 minutes, because slower models came later. With bigger models, the
difference can be far bigger. To get a first guess, start `run`, stop it after a few trainings and use
`plan`.

## How to read the page

- **The score on kept-aside data** is the one to trust. The first score looks better than it is,
  because it was also used to choose.
- **"Compared with the simple guess"** says how much better or worse the first model is. If it is
  hardly better, it isn't worth much.
- **"Too close to call"** means that the order can be luck. The page then compares the models
  repeat by repeat, such as "`0479e2986c` was better than `9120082d58` in 3 of 5 repeats". Even a
  win in every repeat can be luck.
- **"Probably the same model"** means that these choices got exactly the same results.
- **Mistakes** show where a model goes wrong, and in how many repeats.
- **The columns after "Size"** are averages. So a single "largest error" can be higher.
- **The range on kept-aside data** doesn't show how much luck there is in which data was kept
  aside.

## What the project's programs must do

Claude writes these programs, so you need this only to write or check them yourself. `train` and
`test` can be any commands. They run in the project's main folder and get three variables:

| Variable | What it holds |
| --- | --- |
| `FACTORY_SETTINGS` | A JSON file with the `settings` of this try and a `seed`, a number that decides everything random |
| `FACTORY_MODEL` | The folder where `train` saves the model and `test` finds it |
| `FACTORY_RESULT` | The JSON file to write the result to |

Only the `score` is required in the result:

```json
{"score": 4.2, "details": {"answers per second": 900}, "mistakes": ["Worse for children"]}
```

Each JSON field must appear once. A repeated field makes the command result
a failed attempt. If a saved record is ambiguous or contains a negative duration,
model size or seed, the factory stops and identifies the line. Scores can be
negative. Restore damaged records from a verified copy before resuming.

- **Use the seed in the same way for every choice.** For example, seed 0 always holds back the
  same part of the data. Otherwise, comparing repeat by repeat means nothing.
- **Name at most ten mistakes.** If you count one, end it with "(3 times)", such as "3 read as 8
  (3 times)", so that the page knows the same mistake in each repeat.

## What is checked and what isn't

The program checks that every try stays inside the plan, that training stops when its hours are used, and
that each result names the commit, the settings and the data that made it. Kept-aside data can't also be
training data, and has only one final test in each experiment folder. Before
training, final testing or comparison, the factory checks for shared files
even through symbolic links and hard links. Separate copies of the same
observations still need a human check for overlap.

No program checks if:

- the training code reads the kept-aside data anyway. The reviewer is told to look for that
- kept-aside data is used again in another folder, or as a changed copy
- the plan is the one that you approved. `/run-experiments` tells Claude to check
- the score is worked out correctly
