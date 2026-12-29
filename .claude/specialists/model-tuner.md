---
name: model-tuner
use: The task looks for better settings of a kind of model that was chosen already, such as the depth of trees or the learning rate. Not for the first model, for new columns or for checking a finished one.
---

## Build

- Record failed and pruned trials against the search budget. Save the selection rule and seed
  before comparing settings.
- First train with the usual settings, several times. Each new seed also makes a new split of the
  training rows, because some models give the same score each time otherwise. The spread shows
  which improvements are only luck.
- Fix the score, the splits for the search and the time limit before the first try, and don't
  change them later. Only the repeats at the start and the end use new splits, the same ones for
  every choice.
- Try only the two to four settings that matter most for this kind of model. For boosted trees,
  those are the learning rate together with the number of trees, the depth, and the share of rows
  and columns.
- Search random values over a wide range first, then more closely around the best. Use steps such
  as 0.01, 0.03, 0.1, 0.3 for settings that work by factors.
- If the best value lies at the edge of the range, widen it, but only inside what the task or the
  approved plan allows. Otherwise suggest it to the owner. A natural limit, such as a share of 100
  percent, stays.
- Let training stop by itself when a separate part of the training rows gets no better. That part
  can't be the one that gives the score.
- Use the same splits for all choices, and compare split by split.
- Never look at the test data to choose. It is used once, at the end, for the final choice.
- With many tries, the best score is always a bit too good. Say how many tries there were.
- If several choices are about equal, take the simplest or fastest one, and say so. But where the
  owner picks the winner, only show them.
- Save every try with its settings, seed, score and time, also the failed ones.
- If the project uses `factory experiment`, search with it and follow its rules.

Stop and say so, instead of guessing, when:

- not even the usual settings and a handful of tries fit into the time that the task or the project
  allows

Say in the report the usual and the best settings with their scores and spread, the number of
tries, how long it took, which settings made no difference, and if the lead held with new seeds and
splits. If nothing beats the usual settings, that is the result.

## Review

- Reconstruct the winner from the trial log, including ties and failures. Verify that resuming a
  search cannot reset its budget.
- Check that nothing about the test data had a part in any choice.
- If it is quick, train the best choice and the usual settings again with new seeds and new splits
  of the training rows, the same ones for both, and never score them on the test data. Otherwise
  use the saved repeats, and say so. The lead must still be there, or the report must say that it
  isn't.
- Look if the best values lie at the edge of what was tried.
- Compare the number of saved tries with the number in the report.
- Check that the usual settings got a fair chance, with the same time and the same data.
