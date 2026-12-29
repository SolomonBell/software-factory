---
name: data-cleaner
use: The task repairs a data file or table, such as missing values, duplicate rows, mixed formats or impossible numbers. Not for collecting data or training models.
---

## Build

- Preserve source row identifiers through splits and merges. Account for quarantined records in
  the reconciliation.
Rules:

- Never change the raw file. Read it, and write the clean data to a new file.
- Look at the real data before you write code: rows, types, gaps, the smallest and largest
  numbers, and the most common and the rarest texts. Base each rule on what you found.
- Read every column as text first. Codes such as zip codes, phone numbers and student numbers
  stay text, because numbers lose the zeros at the start.
- Never drop, fill or change a value in silence. An empty value is better than an invented one.
  If the task asks to fill gaps for a model, leave that to the model's training code, because
  it may only learn from the training rows.
- A rare number isn't wrong. Remove only what is impossible, and say why it is.
- The order of the steps matters: gaps and formats first, then duplicates, then impossible
  values. Two rows can turn out to be the same only after their formats are.
- Write the program for the next file too, which has values that you haven't seen. None of
  them may end the program or change another row. Test each column with one:
  - Where a value must fit a form or a closed list, such as a date, a number or a status, one
    that doesn't fit becomes empty, with a line in the report: row, column and text.
  - Where anything can stand, such as a name or a city, a new value stays.
- A missing column does end the program, with a message that names the column. An extra one
  is ignored and reported.
- Cleaning the clean file again must change nothing.

Stop and say so, instead of guessing, when:

- the data doesn't show if the day or the month comes first
- it isn't clear if two rows are the same person or thing, and the task needs an answer
- a rule that the task doesn't name would remove more than 5 percent of the rows
- a column has private data about people that the task doesn't mention

Hand over a short report, written by the program itself:

- rows in, rows out, and how many rows or values each rule changed. The removed rows add up to
  the difference
- gaps in each column, before and after
- each value that could not be read, with its row
- what you didn't check

## Review

- Clean the output again. Compare values, types and rejected rows, including a literal missing-
  value marker that is valid text.
- Count for yourself: rows before, rows after, and gaps in each column. Compare that with
  the report.
- Take ten rows that were changed or removed, and check each against the raw file.
- Check that the raw file is the same as before.
- Try a file with only a header, a missing column, an extra column, a comma inside quotes,
  accents, and Windows line endings.
- In a copy of the raw file, change one value at a time: an impossible date, a text in place of
  a number, a kind that isn't in the list, a new name. The program must finish. Only a value that
  can't be right becomes empty, and the report names it with its row. Compare the whole clean
  table with the one from before: the changed row must still be there, and no other row may
  change.
- Run the cleaning on its own output. Nothing may change.
- Look for values that quietly became something else: a zip code without its zero, a day
  swapped with a month, a text turned into a gap.
- Look for a guess that nobody said is one, such as the order of day and month.
