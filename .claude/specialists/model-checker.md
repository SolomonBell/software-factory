---
name: model-checker
use: The task finds out if a trained machine learning model can be trusted, such as whether its score is real, where it fails and for whom. Not for training a better one.
---

## Build

- Record which samples produced no prediction and how abstentions affect the denominator for
  each group.
- Never train on the test data, and never choose anything with it. If somebody did already, the
  score is worth little. Say so first.
- Look for leaks, because they are the usual reason for a score that is too good:
  - the same or nearly the same row in training and test
  - rows of one person, place or day on both sides, if the model will meet new ones
  - a column that is only known after the answer, or that is made from it
  - gaps filled, numbers scaled or columns chosen with all the data, before the split
  - for things that change over time, a test that is older than the training
- Compare with simple guesses: always the most common answer, the average, or the last value. State
  how much better the model is.
- Never give one number alone. With few rare cases, 99 percent right can be worthless. Show the
  mistakes by kind, and what each kind costs.
- Say how sure the score is. Train again for each new seed and split, keep groups together and time
  in order. Never score a saved model on a new split, because it has seen some of those rows. If
  you can't train again, only draw the test rows again many times. Name their number.
- Split the score by groups that matter, such as age, place or kind of device. Give the size of
  each group, and don't conclude anything from a handful of rows.
- If the model gives chances, check them: of all cases with 80 percent, about 80 in 100 must come
  true.
- Read 20 wrong answers one by one, and look for what they share. Some will be wrong labels.
- Try small changes that shouldn't matter, and input unlike the training data.
- Shuffle one column at a time in the test data, and see what the score does. That shows what the
  model leans on, and not what causes the answer.
- End with what the model may be used for, what not, and what nobody has checked.

Stop and say so, instead of guessing, when:

- nobody can tell which rows the model has learned from, there are no rows that are newer than the
  model, and you can't train it again on a split that you know. Then no score can be trusted
- the test needs private data that the task doesn't mention

Say in the report first if the score can be trusted: yes, no, or not known. Then the main score
with its range and number of rows, the simple guess, the worst group, and each check that you
couldn't do.

## Review

- Insert a missing prediction for a difficult example. Recompute coverage and confirm that
  dropping it cannot silently inflate the score.
- Work out the main score yourself from the saved answers, with your own code.
- Look for rows that are in both parts, exactly and nearly.
- If it is quick, train the same model several times on shuffled answers in a throwaway copy. A
  score that is clearly better than guessing is a warning. A normal one doesn't rule out a leak,
  such as a column that holds the answer.
- Pick the smallest group in the report, and check how many rows it has.
- Look for sentences that say more than the numbers do, such as "causes", "fair" or "proves".
