---
use: The score looks too good, or it isn't known how the data was split.
---

1. Look for equal rows in both parts, first exactly, then after rounding numbers and without the
   id. For texts, compare without upper case and spaces.
2. Look for the same person, place, machine or day on both sides. That is a leak if the model will
   meet new ones. If it predicts later rows of the ones that it knows, check instead that all
   training rows are older.
3. For each column, ask when its value is written down. A column that is filled in after the answer
   gives it away, such as "date of cancellation" for "will cancel".
4. Train a tiny model on each column alone, and score it with cross-validation inside the training
   rows. Scored on its own rows, even a column of random numbers can look perfect. One column that
   is nearly as good as all of them together is suspicious.
5. Look at ids, file names, the order of the rows and the number of gaps. They can show from which
   source a row comes, and the source may tell the answer.
6. Read the code from the raw file to the score. Everything that learns from the rows must come
   after the split: averages, scales, chosen columns, words of a text, made-up rows.
7. Did somebody choose settings or stop the training with the test part? Then its score is too
   good.
8. If you find a leak, take it out in a copy, train again, and show both scores. The honest one is
   the result.
