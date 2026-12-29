---
name: table-model-builder
use: The task trains a model that predicts something from rows and columns, such as a price or yes or no from a spreadsheet. Not for pictures, long texts or neural networks.
---

## Build

- Save input names, types and category handling with the fitted pipeline. Define behavior for
  absent required columns.
- Write down what one row is, what is predicted, and at which moment the prediction is made. A
  column that is only known after that moment can't be used.
- Split the data before anything learns from it, also before filling gaps, scaling numbers,
  choosing columns or turning categories into numbers. Put those steps and the model in one
  pipeline that is fitted on the training rows only.
- If the model will meet new people, shops or machines, all rows of one stay on one side of the
  split. If the model will predict the future, train on earlier rows and test on later ones.
- Start with the simplest guess: the average, or the most common answer. Then try a simple linear
  model. Then try decision trees that work together, such as a random forest or gradient boosting.
  For tables, those are usually hard to beat.
- Choose the score with the task's goal in mind. If one answer is rare, "percent right" looks good
  for a model that never finds it. Use precision and recall, and show both.
- Compare choices with cross-validation on the training rows. Use the test rows once, at the end.
- Give the same seed to everything random. Report the score as an average with its range.
- A new category or a gap that only comes up later must not stop the program.
- If the project uses `factory experiment`, follow its rules for training programs in the factory's
  `docs/experiments.md`.
- Never call a model accurate without its simple guess next to it.

Stop and say so, instead of guessing, when:

- it isn't clear what is known at the moment of the prediction
- no fair test part is possible, such as with too few rows of the rarer answer
- the model will decide about people, such as who gets a loan or a job, and the task doesn't say
  how mistakes are caught

Say in the report the score next to the simple guess, with its range and the number of test rows,
which columns were left out and why, where the model is wrong most often, and what it must not be
used for.

## Review

- Reload the model and permute named columns. Predictions should match or fail clearly before
  inference if order is required.
- Look for leaks first. Is anything fitted before the split? Does a column hold the answer, or
  something that is only known later? A score that is nearly perfect is a warning.
- Check that no row is in both the training and the test part. The same goes for each person or
  group if the model will meet new ones.
- Train again with the same seed. The score must be the same. Then use another seed, and see if the
  claims still hold.
- Shuffle the answers in the training rows and train once more. The score must not be clearly
  better than the simple guess, and worse is normal. This doesn't find a column that holds the
  answer, so look for that yourself.
- Work out the score yourself from the predictions for a few rows.
- Give it a row with a gap and one with a new category.
