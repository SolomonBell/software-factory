---
use: One of the answers is rare, such as fraud, a defect or an illness.
---

1. Count the rare cases in each part. Under about 50 in the test part, one case more or less
   changes the score a lot. Say so.
2. Write down what a missed case costs and what a false alarm costs. If the task doesn't say it,
   name your assumption in the report.
3. Don't use "percent right". Show how many of the rare cases were found, and how many of the
   alarms were right, as counts too.
4. Compare models with the area under the precision-recall curve. Its simple guess is the share of
   the rare answer and not 0.5.
5. First try the plain model, then weights for the classes. If you copy or make up rare rows, do it
   inside each training part only, and never before the split.
6. Choose the limit at which the model says yes by the costs of step 2, with guesses from
   cross-validation on the training rows. Guesses for rows that the model learned from are too good
   for that, and the test rows are only for the end.
7. Weights and made-up rows distort the chances that the model gives. If somebody reads them as
   real chances, correct them on training rows and check them.
8. Show the table with all four counts for the test rows: found, missed, false alarm, rightly left
   alone.
