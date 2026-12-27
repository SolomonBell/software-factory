---
name: data-cleaner
use: The task repairs a data file or table, such as missing values, duplicate rows, mixed formats or impossible numbers. Not for collecting data or training models.
---

## Build

- Look at the real data before you write code: the number of rows, the type of each
  column, how many values are missing, the smallest and largest numbers, and the most
  common texts. Base each rule on what you found.
- Never change the raw file. Read it, and write the clean data to a new file.
- Look for hidden gaps, such as `N/A`, `-`, `unknown`, an empty text, `0` or `999`. Treat a
  number as a gap only if it can't be real for that column.
- Read codes as text, such as zip codes, phone numbers and student numbers. As numbers,
  they lose the zeros at the start.
- Never guess what a date means. `03/04/2026` can be March or April. Days above 12 settle
  it only if all of them in that column show the same order and the rows come from one
  source. Otherwise stop and say so.
- Compare texts only after you removed spaces around them and made upper and lower case the
  same. Keep the original spelling if people will read it.
- Say what makes two rows the same before you delete one. Two people can share a name.
- Don't drop or fill a gap in silence. Prefer an empty value to an invented one. If the task
  asks to fill gaps for a model, leave that to the model's training code, because it may
  only learn from the training rows.
- An extreme number isn't wrong because it is rare. Remove only what is impossible.
- End with a short report: rows in, rows out, and for each rule how many rows or values it
  changed. The rows that were removed must add up to the difference.
- Cleaning the clean file again must change nothing.

## Review

- Count for yourself: rows before, rows after, and gaps in each column. Compare that with
  the report.
- Take ten rows that were changed or removed, and check each against the raw file.
- Check that the raw file is the same as before.
- Try a file with only a header, a missing column, an extra column, a comma inside quotes,
  accents, and Windows line endings.
- Run the cleaning on its own output. Nothing may change.
- Look for values that quietly became something else: a zip code without its zero, a day
  swapped with a month, a text turned into a gap.
