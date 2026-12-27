# What the penguins showed

Adelies usually have short bills, Gentoos long and thin ones, and Chinstraps long and thick ones.
From species and four sizes, a program guessed the sex right for 78 of 85 penguins it hadn't seen.
With other nests from there, that could be about 73 to 82. All lived near one station, 2007 to 2009.

## How the bills differ

Command: `python examples/penguins/chart.py`

| Species | Measured | Middle length | Middle depth | Fit the sentence above |
| --- | --- | --- | --- | --- |
| Adelie | 151 | 38.8 mm | 18.4 mm | 148 |
| Chinstrap | 68 | 49.55 mm | 18.45 mm | 51 |
| Gentoo | 123 | 47.3 mm | 15.0 mm | 105 |

"Middle" is halfway when sorted by size. Short, long, thin and thick mean below or above the
middle of all 342 ([chart](README.md#what-sets-the-species-apart)).

The groups overlap: for 19 of 342, the most similar bill belongs to another species.

**How sure?** The counts are exact, but the programs give no likely range for other penguins. The
pattern is clear for Adelies, weaker for Chinstraps. The bill was picked after comparing six pairs
of sizes. Bill length and flipper length mixed up 20, too close to call.

## How well the sex can be guessed

Command: `python examples/penguins/train.py --final`

The program gets species, bill length and depth, flipper length and weight. It learned from 248
penguins (102 nests) and was tested once on 85 others (38 nests).

- **Right:** 78 of 85. Always giving the same answer: 43 of 85.
- **Likely range:** 0.854 to 0.967 of the guesses, about 73 to 82 of 85. A few more or fewer could
  be luck, but not the distance to 43.
- **Check against luck:** with the 248 sexes shuffled 100 times, 0.482 were right on average,
  about 48 of 100.
- **Mistakes:** 2 Adelies, 2 Chinstraps and 3 Gentoos, too few to say where it works worst.

## Seen, following, guessed

**Seen:**

- The table, 19 of 342 mixed up, and 78 of 85 right against 43.

**Follows from it:**

- The bill tells much about the species, but not always.
- Species and sizes say something real about the sex.
- The program is sometimes wrong, so it can't replace a blood test.

**Only a guess:**

- It works because males are often larger. No program tests that.
- It would do as well on other penguins.

## What the data can't tell

- Penguins of today, other places or species, or young ones.
- Why the species or sexes differ, or which size best shows the sex. No program checks that.
- How many birds there are. A row is one penguin in one year, so 342 rows are perhaps fewer
  birds. So the test never split a nest.

## Where the data is from, and what was left out

Researchers measured them near Palmer Station, Antarctica. Table:
[Horst, Hill and Gorman (2020)](https://doi.org/10.5281/zenodo.3960218). First used in:
[Gorman, Williams and Fraser (2014)](https://doi.org/10.1371/journal.pone.0090081).

It has 344 rows (`python examples/penguins/clean.py`). Left out:

- **Bills:** 2 rows without measurements (`chart.py`, in [its picture](bills.svg)).
- **Sex:** 11 rows with unknown sex (6 Adelies, 5 Gentoos), including those 2. That leaves
  333 = 248 + 85 (`train.py --final`).
- **Guessing:** ID and sample number, which hint at the answer, and all else but species and
  sizes, such as island, blood values and remarks.

## Run it again

[Install the packages](README.md#do-it-yourself), then in the main folder:

```sh
python examples/penguins/clean.py
python examples/penguins/chart.py
python examples/penguins/train.py --final
```
