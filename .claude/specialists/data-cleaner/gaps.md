---
use: A column has missing values, or values that may stand for one.
---

1. Count what is really empty, and texts that have only spaces.
2. Look among the most common values of each column for hidden gaps: `N/A`, `na`, `null`, `-`,
   `?`, `unknown`, `TBD`, `0`, `-1`, `99`, `999`, `9999`.
3. Decide for each column on its own if the value can be real. A temperature of 0 can be, and a
   person's height of 0 can't. `NA` can be Namibia's country code, and "Null" is a real last name.
4. A number stands for a gap if it lies far away from all others and comes up often. If only one
   of the two is true, look at those rows before you decide.
5. Turn off the reader's own list of gaps, and give it yours for each column. Otherwise it
   turns real texts into gaps before you see them.
6. Write all gaps in one way. Keep "doesn't apply" apart from "not known" if the data does.
7. Count the gaps again for each group, source or year. If one group has most of them, say so,
   because an average over the rest would mislead.
8. A row isn't useless because of one gap. Drop it only if the task's key is missing.
9. Don't turn a column of whole numbers into decimals because it has gaps.
