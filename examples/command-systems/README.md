# Example: which system is a command for?

**A small model is right for 515 of 800 commands, or 64.4%.** It reads one sentence, such as "Manage
disk partitions.", and guesses if the command is only for Linux, only for a Mac, only for Windows, or
for all systems.

- **How sure that is:** with other commands from the same collection, the share could be anywhere
  between 58.7% and 69.8%.
- **Next to two simple ways:** always saying "all systems" is right for 49.9%. A rule that looks for the
  name of a system is right for 55.5%. The lead of the model over that rule is 8.9 points, and luck
  alone doesn't explain it: its range is 2.7 to 14.6.
- **What gets mixed up:** mostly Linux and all systems. 106 of 296 Linux commands were taken for "all
  systems", and 64 the other way round. The model finds few of the rare ones: 13 of 49 Mac commands and
  23 of 56 Windows commands.
- **Does it do more than find the name of a system? Yes, a bit.** Of the 751 sentences that name no
  system, it is right for 62.6%, and always saying "all systems" for 53.0%. It learned words such as
  "partition" for Linux and "registry" for Windows.

So it is better than the simple ways, but not good enough to rely on. It was built with the help of two
of the factory's [specialists](../../docs/specialists.md#the-list): the data collector and the text
model builder.

## The data

The sentences are from the [tldr pages](https://github.com/tldr-pages/tldr), a free collection of short
help pages for terminal commands. A terminal is a window where you type commands instead of clicking.

- **Source:** the file `tldr.zip` of
  [release v2.2](https://github.com/tldr-pages/tldr/releases/tag/v2.2), dated March 7, 2025. It was
  downloaded on December 27, 2026.
- **Made by:** the [tldr-pages team](https://github.com/orgs/tldr-pages/people) and
  [contributors](https://github.com/tldr-pages/tldr/graphs/contributors).
- **License:** [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
  It allows passing the sentences on if the project is named. The table `commands.csv` stays under
  this license, and not under the [license of this repo](../../LICENSE).
- **Changed here:** only the first sentence of each page is used, pages that only name another command
  are left out, and the commands for all systems were drawn at random.

**Why not the newest release?** The file of v2.3 was replaced on the day this example was planned, although
that release is older. The program accepts only a file with one fixed checksum, a kind of
fingerprint, so a file that changes would soon stop it.

## How it was collected

The program `collect.py` downloads the file once, 12.6 MB. It checks the size, the fingerprint and the
license inside, and stops if one is wrong. The big file stays on your computer and isn't in this repo.

The collection has a folder for each system. Four of the English ones are the groups here: `common` (all
systems), `linux`, `osx` (Mac) and `windows`. This is how the rows were chosen:

| Step | All | `common` | `linux` | `osx` | `windows` |
| --- | --- | --- | --- | --- | --- |
| English pages | 5,467 | 3,492 | 1,405 | 351 | 219 |
| Without pages that only name another command | 5,166 | 3,402 | 1,363 | 210 | 191 |
| Without exact copies | 5,162 | 3,402 | 1,359 | 210 | 191 |
| **In the table** | 4,000 | 2,240 | 1,359 | 210 | 191 |

The table should have at most 4,000 rows. So every row of the three smaller groups stayed, and the rest
was filled up with `common` rows, drawn at random. The draw is fixed, so it gives the same rows each time.

A page that only names another command says "This command is an alias of ...". That says nothing about
what the command does.

## How the model was made and tested

- **The model counts words** and pairs of words, and learns how much each one speaks for each group. This
  is called TF-IDF with logistic regression. It never sees the name of the command.
- **800 rows were kept aside** for one test at the end. The model learned from the other 3,200.
- **Related commands stay together.** `pacman` and `pacman --query` are one family, and so are all names
  with the same first part. Commands with the same sentence stay together too. Otherwise the test would
  ask what the model had already seen.
- **Four versions were compared** on the 3,200 rows, cut into five blocks. Each block was guessed once by a
  model that learned from the other four. The version with the best average of the four groups won.
- **The test was done once,** with the winner. The rule for "better" was fixed before: the whole range of
  the lead has to be above 0.
- **The ranges** come from drawing the families of the test part again at random, 2,000 times. 95 of 100
  draws lie inside.

These are the four versions on the 3,200 rows. "Equal weight" means that a rare group counts as much as
a common one. C says how freely the model may trust single words.

| Version | Share right | Average of the four groups |
| --- | --- | --- |
| C 1 | 69.0% | 35.3% |
| C 10 | 69.9% | 42.0% |
| **C 1, equal weight** | 66.8% | 51.5% |
| C 10, equal weight | 68.5% | 48.1% |

## What came out

The second number is the average of the four groups. It matters because "all systems" is right half of
the time without knowing anything, but never finds a Linux, Mac or Windows command.

| On the 800 test rows | Share right | Range | Average of the four groups | Range |
| --- | --- | --- | --- | --- |
| **Model** | 64.4% | 58.7% to 69.8% | 50.6% | 44.4% to 58.1% |
| Model without system words | 62.5% | 57.1% to 67.8% | 47.8% | 42.3% to 53.8% |
| Word rule | 55.5% | 47.5% to 63.1% | 32.6% | 29.6% to 37.4% |
| Always common | 49.9% | 41.6% to 57.8% | 25.0% | 25.0% to 25.0% |

- **The word rule** looks for 14 names, such as Linux, Ubuntu, macOS, Apple, Windows and PowerShell. If it
  finds none, or names of several systems, it says `common`.
- **The model without system words** learned and was tested with these names taken out. It lost only a
  little. This is the second sign that the model does more than find a name.

This is what the model said for each group:

| Really | Said `common` | Said `linux` | Said `osx` | Said `windows` | Right |
| --- | --- | --- | --- | --- | --- |
| `common` | 310 | 64 | 10 | 15 | 310 of 399 |
| `linux` | 106 | 169 | 10 | 11 | 169 of 296 |
| `osx` | 21 | 13 | 13 | 2 | 13 of 49 |
| `windows` | 18 | 14 | 1 | 23 | 23 of 56 |

The word rule found 36 of the 296 Linux commands, 2 of the 49 for a Mac and 8 of the 56 for Windows.

These words spoke most for each group:

| Group | Strongest words |
| --- | --- |
| `common` | image, git, repository, github, convert, cli |
| `linux` | linux, desktop, debian, devices, packages, selinux |
| `osx` | macos, for macos, daemon, configuration, the system, notification |
| `windows` | windows, powershell, values, directory, or, display |

Some are names of things that only one system has, such as SELinux. Others only show how the authors
write: "display or" speaks for Windows. Three made-up sentences show typical mistakes:

- "Display or change the date." is taken for Windows, although every system can do that.
- "Show how much memory a program uses." is taken for Linux.
- "Change the volume of the speakers." is taken for Linux, also if it was meant for a Mac.

## What it doesn't show

- **The folder isn't proof of where a command runs.** It is where the project filed the page. `hlint` is
  in the Linux folder, but also runs on a Mac and on Windows.
- **Nobody could get all of them right.** In the table, 78 commands stand in several groups, and so do 52
  sentences.
- **The shares depend on the mix.** `common` is rarer here than in the collection, and a bit rarer in the
  test part than in the rest. With another mix, the shares would be different.
- **There are few test rows for a Mac and for Windows,** 49 and 56. Their numbers are rough.
- **Some sentences are nearly the same** in both parts, such as "Convert A to B" and "Convert B to A". For 6
  of the 800 test rows, the learning part has a sentence with almost the same words.
- **The kind of model wasn't chosen blindly.** A trial while planning scored similar models on about 3,200
  rows with another split, so some of the test rows were probably among them. No choice was made with the
  scores of this test.
- **Only English was tried,** with pages from March 2025, and only the short style of this collection.
- No Mac, no Windows and no graphics card was tried for the programs themselves.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place for the
packages, and install what the training needs (about 240 MB, free):

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r examples/command-systems/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

To compare the versions, without the test part and without the internet:

```sh
python examples/command-systems/train.py
```

To do that and the final test, first delete `examples/command-systems/result.json` in your copy.
Otherwise the program refuses, because the test is meant to be done once:

```sh
python examples/command-systems/train.py --final
```

This took 12 seconds (Linux, Python 3.13, one core of a 2.8 GHz Intel Xeon, no graphics card).

To see the saved result again, without any package:

```sh
python examples/command-systems/rules.py
```

To collect the table again, also without any package. It needs the internet the first time:

```sh
python examples/command-systems/collect.py
```

## The files

| File | What it does |
| --- | --- |
| `collect.py` | Downloads the release once, checks it and writes the table |
| `commands.csv` | The table: command, sentence and group. From the tldr pages, CC BY 4.0 |
| `train.py` | Trains and compares the versions, and does the final test with `--final` |
| `rules.py` | The split, the word rule, the scores and how sure they are |
| `result.json` | The saved result with every guess, as one letter each. `train.py` writes it |
| `requirements.txt` | The packages, with exact versions. The factory itself doesn't need them |
| `.gitignore` | Keeps the big file out of the repo |
