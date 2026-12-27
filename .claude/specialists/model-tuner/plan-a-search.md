---
use: The task doesn't say what to try, or how many tries are allowed.
---

1. Measure how long one training takes, and how far the score of the usual settings moves between
   five seeds that also make new splits of the training rows. Without new splits, some models give
   the same score each time. Tries times time must fit the limit, so take fewer tries if it
   doesn't.
2. Choose settings by the kind of model:
   - linear: only the strength of the penalty, from 0.0001 to 10,000 in factors
   - random forest: the smallest number of rows in a leaf and the share of columns at each split.
     More trees only cost time
   - boosted trees: learning rate, depth or number of leaves, share of rows and columns, with the
     number of trees found by stopping early
   - neural network: first the learning rate, then the size, then how much it is held back
3. Draw random values, for factors evenly on the logarithm. About 30 tries find most of the gain
   with two to four settings. A full grid wastes tries.
4. Then 20 tries around the best third, and stop if nothing beats the best by more than the spread.
5. Weak tries may end early, after a part of the rounds, if all get the same part. Slow learners
   lose unfairly by that, so don't cut before a third.
6. Train the best three and the usual settings again, with at least five new seeds that also make
   new splits of the training rows, the same ones for every choice. Groups stay together, and time
   stays in order. Choose by the differences on the same splits.
7. Say honestly if the usual settings are as good. That is a common and useful result.
