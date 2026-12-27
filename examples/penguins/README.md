# Example: cleaning a messy table of penguins, and a chart of it

One program turns a raw table into a clean one, with real public data. A model that learns
from a table needs one clear way to write each thing. A second program draws a chart from the
clean table. This example doesn't train a model.

It was built with the help of two of the factory's [specialists](../../docs/specialists.md#the-list):
the data cleaner and the chart maker.

## What sets the species apart

<img src="bills.svg" width="520" alt="A dot chart of the bills of 342 penguins, with the length from left to right and the depth from bottom to top. Most Adelie penguins are on the left, with short bills. Most Gentoos are at the bottom right, with long and thin bills. Most Chinstraps are at the top right, with long and thick bills. The groups overlap a little.">

Each mark is one penguin. The depth of a bill is its height from top to bottom, so a thick bill
is a deep one. "Long" and "thick" mean more than the middle one of all these penguins, which is
44.45 mm for the length and 17.3 mm for the depth. The middle one is the value that you find
halfway when you sort them all by size.

| Species | Penguins | Middle length | Middle depth | Fit the title |
| --- | --- | --- | --- | --- |
| Adelie | 151 | 38.8 mm | 18.4 mm | 148 |
| Chinstrap | 68 | 49.55 mm | 18.45 mm | 51 |
| Gentoo | 123 | 47.3 mm | 15.0 mm | 105 |

**How the two measurements were chosen.** The table has four sizes of each penguin, so there are
six pairs. For each pair, the program looks for the penguin that is most similar to each one. If
that is a penguin of another species, the pair mixes them up. Fewer mix-ups are better. Before
that, each size is divided by how much it varies, so that grams don't count more than millimeters.

| Pair | Mixed up, of 342 |
| --- | --- |
| bill length and bill depth | 19 |
| bill length and flipper length | 20 |
| bill length and body mass | 30 |
| flipper length and body mass | 96 |
| bill depth and body mass | 101 |
| bill depth and flipper length | 107 |

The first two are too close to call. Bill length with flipper length would do about as well. What
helps most is the bill length, which is in all three of the best pairs.

**What the chart doesn't show:**

- The species overlap a little, so the bill alone doesn't always tell the species.
- Two penguins without any measurement are left out.
- Four times, two penguins lie on exactly the same spot and look like one darker mark.
- These are the penguins that were measured in this study, and not all penguins.

## The data

The table has 344 rows and 17 columns. Researchers measured penguins of three species near
Palmer Station in Antarctica, in the years 2007 to 2009. It comes inside the Python package
`palmerpenguins`, so nothing is downloaded from a data website.

- **Source:** Horst AM, Hill AP, Gorman KB (2020).
  [palmerpenguins: Palmer Archipelago (Antarctica) penguin data](https://allisonhorst.github.io/palmerpenguins/).
  <https://doi.org/10.5281/zenodo.3960218>
- **First used in:** Gorman KB, Williams TD, Fraser WR (2014). Ecological Sexual Dimorphism and
  Environmental Variability within a Community of Antarctic Penguins (Genus Pygoscelis). PLoS ONE
  9(3): e90081. <https://doi.org/10.1371/journal.pone.0090081>
- **License of the data:** [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Everybody may
  use and change it without asking. The [project of the data](https://github.com/allisonhorst/palmerpenguins#license)
  and the description of the Python package both say so.
- **License of the Python package:** its code has another license, MIT.

## What was wrong

| In the raw table | How many | What the program does |
| --- | --- | --- |
| Long column names with spaces and brackets, such as `Culmen Length (mm)` | 17 columns | Short names, such as `bill_length_mm`. "Culmen" is the upper edge of the bill |
| Gaps written as the text `NA` | 336 values | Leaves the value empty. That is the only sign for a gap |
| Long species names, with `Penguin` in one and `penguin` in the others | 344 values | `Adelie`, `Gentoo` or `Chinstrap` |
| Sex in capital letters | 333 values | `male` or `female` |

The gaps are in these columns:

| Column | Gaps |
| --- | --- |
| `bill_length_mm` | 2 |
| `bill_depth_mm` | 2 |
| `flipper_length_mm` | 2 |
| `body_mass_g` | 2 |
| `sex` | 11 |
| `delta_15_n` | 14 |
| `delta_13_c` | 13 |
| `comments` | 290 |

In `comments`, a gap only means that nobody wrote a remark. The two `delta` columns are
measurements from the blood, which say something about what a penguin eats.

**Some of the expected mess wasn't there.** All 344 dates already looked like `2007-11-11`.
There were no spaces around values and no equal rows. The program checks these things anyway,
and its report says 0.

## What came out

This is the program's report:

```text
Rows in                                     344
  removed: exact copy of an earlier row       0
Rows out                                    344
Changed by each rule
  columns renamed                            17
  values with spaces around them removed      0
  NA turned into an empty value             336
  species shortened                         344
  sex written in small letters              333
  dates changed                               0
```

The raw file was the same before and after. Cleaning the clean table again gave exactly the same
file, with 0 for every rule.

**The program doesn't guess.** An unknown word, a date in another format, a text in place of a
number, or a size of 0 or less stops it. It then names the row and writes nothing. For example,
`03/04/2008` can be a day in March or in April. It can't notice every mistake: a size that is far
too large would pass.

## What was left alone

- **No row was removed.** One row is one penguin in one year of the study.
- **Penguins that may be the same.** There are only 190 different IDs for the 344 rows, because
  the IDs were used again in other years. 60 pairs of rows have the same species and ID. In 28 of
  these pairs, the sex or the island differs. So an ID alone doesn't say which bird it is, and
  nothing was merged. Together, `study` and `id` are different in every row.
- **Two rows without any measurement:** `N2A2` in study `PAL0708` and `N38A2` in study `PAL0910`.
  Their remark says "Adult not sampled."
- **Two columns with only one value:** `region` and `stage`. A model can't learn from them.
- **Very small and very large penguins.** They weigh from 2700 to 6300 grams, which is possible.
- **The text of every number.** Five `delta` values have a long tail, such as
  `8.3945900000000009`. It probably comes from a computer's rounding.

The only thing that was left out is the Latin name, because each species has just one:

| Species | Latin name in the raw table | Rows |
| --- | --- | --- |
| `Adelie` | Pygoscelis adeliae | 152 |
| `Gentoo` | Pygoscelis papua | 124 |
| `Chinstrap` | Pygoscelis antarctica | 68 |

**Before you train a model,** decide what to do with the gaps, the two empty rows and the columns
with one value. If you fill gaps, for example with the average, work that out only from the rows
that the model learns from. Otherwise it gets a peek at the test.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place for the
packages, and install what the example needs:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r examples/penguins/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`. Windows
wasn't tried.

Then clean the table:

```sh
python examples/penguins/clean.py
```

The clean table is now in `examples/penguins/data/penguins.csv`. To see that a second cleaning
changes nothing, clean that file into another one:

```sh
python examples/penguins/clean.py --from examples/penguins/data/penguins.csv --to examples/penguins/data/again.csv
```

`--from` and `--to` also work alone. The program refuses to write over the table that it reads.

To draw the chart again from the clean table, and to see the numbers from above:

```sh
python examples/penguins/chart.py
```

It writes `examples/penguins/bills.svg`, and the same table always gives the same file. If the
title isn't true for a table, the program stops and draws nothing. It also has `--from` and `--to`.

## The files

| File | What it does |
| --- | --- |
| `clean.py` | Cleans the table and prints the report. It uses only what comes with Python |
| `chart.py` | Compares the pairs of measurements and draws the chart. It also uses only what comes with Python |
| `bills.svg` | The chart. The program writes it, so don't change it by hand |
| `requirements.txt` | The package with the table and what it brings along, with exact versions. The factory itself doesn't need them |
