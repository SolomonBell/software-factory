---
name: feature-maker
use: The task makes new columns from the columns of a table, so that a model can learn more from them, such as the weekday from a date. Not for repairing the data or choosing the model.
---

## Build

- For each new column, write one sentence that says why it could help. Try ideas from the subject first,
  and blind combinations last.
- A column may use only what is known at the moment of the prediction. For "the last 30 days", the
  day itself and everything after it stay out.
- Anything that is learned from many rows comes from the training rows only: averages, scales, common
  categories, the words of a text. Put it in the pipeline with the model, so that it can't leak.
- Never replace a category with the average answer of its group, unless that average is worked out
  without the row itself.
- Ideas that often help: parts of a date, the time since something, a rate instead of two numbers,
  the difference to the usual value, how often something happened, and a mark for "was missing".
- Hours, weekdays and directions go around in a circle. For models that calculate with distances, use sine
  and cosine.
- Skewed amounts, such as prices, can need a logarithm. Say what happens with zero and below.
- Think of a division by zero, a new category and a gap. The program must go on, and the result must
  still make sense.
- Measure each group of columns: the same model and splits, with it and without it. Keep what helps by more
  than the usual spread, and take the rest out again.
- Give each column a name with its unit, such as `days_since_visit`.

## Review

- Choose the three strongest new columns. For each, ask what is known at that moment, and look for the
  answer hidden in it.
- Change the test rows in a throwaway copy. No value of a training row may change.
- Work out three values by hand from the raw rows.
- Give it one single row, an unknown category, a gap and a zero.
- Repeat the comparison with and without the new columns, with other seeds.
