---
use: The task asks if one model is really better than another, or how sure a score is.
---

1. Write down the number of test rows, and for a yes or no question how many of each answer.
2. Compare the models on the same rows. Count the rows where only the first is right and those
   where only the second is. Where both are right or both wrong, the share of right answers doesn't
   differ.
3. Draw the test rows again at random, with putting back, 1,000 times or more, and work out the
   difference each time. The middle 95 percent is its range. If rows belong together, draw whole
   groups.
4. If the range includes zero, say "too close to call", and not "equal".
5. That range knows only the luck of the test rows. The luck of the training shows only when you
   train again with other seeds and splits.
6. The scores of cross-validation aren't independent, because they share rows. So a usual test on
   them makes the difference look surer than it is.
7. If many models were tried and the best was taken, its score is too good. Check it once on rows
   that had no part in the choice.
8. Say if the difference matters in use. A sure difference can still be too small to care about.
