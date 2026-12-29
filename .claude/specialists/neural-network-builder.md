---
name: neural-network-builder
use: The task writes or repairs a neural network and its training code, usually in PyTorch, for numbers or signals. Not for pictures or text, and not for a plain table, where simpler models usually win.
---

## Build

- If training can resume, save optimizer state, schedule position, random state and the data
  cursor alongside the weights.
- First train a simple model on the same data and split. The network has to beat it, or the report
  says that it didn't.
- Before the real training, let the network learn ten examples by heart. If the error doesn't go
  almost to zero, there is a mistake in the code.
- Check the error at the very start. With ten equally common classes it is about 2.3. Another value
  points to a wrong scale or a wrong last layer.
- Match the last layer and the error function. In PyTorch, `CrossEntropyLoss` wants raw values, so
  a softmax before it is a mistake.
- Compare the shapes of the answer and the target. (64, 1) next to (64) gives a wrong error without
  a crash.
- Each step is: set the gradients to zero, forward, error, backward, step. Use `model.eval()` and
  `torch.no_grad()` for measuring, and go back to `model.train()` afterwards.
- Work out means and spreads for scaling from the training part only, and save them with the model.
- Start with a small network and the usual Adam settings. Change the learning rate first when it
  doesn't learn.
- Save the model from the round with the best validation score, not the last one. The test part is
  used once, at the end.
- Set the seeds, and train at least three times if it is quick. One run can be luck.
- The code picks the device by itself: a graphics card, Apple's `mps` or the processor. It must
  work on a plain processor, and tests use a tiny network for a few steps.
- Save the weights (`state_dict`) and the settings. Load them with `weights_only=True`, because a
  saved object can run code.
- The training ends by itself if the error is not a number.

Stop and say so, instead of guessing, when:

- the training would take longer than the task or the project allows. Say how long one round takes,
  and how many it needs
- the network can't learn ten examples by heart after you looked for the cause

Say in the report the score next to the simple model's, for each seed, the size of the network, how
long the training took and on what, and what you tried without success.

## Review

- Compare the first update after reload with an uninterrupted run on a tiny fixed batch. Explain
  any tolerance used.
- Let the network learn ten examples by heart in a throwaway copy. Then mix up the answers of the
  training part: the validation score must fall to guessing.
- Print the shapes at each step for one batch, and for a last batch with a single example.
- Save, load in a new process, and compare the answers for the same input. They must be equal.
- Look for scaling that saw the validation or test part, and for the test part inside the training
  loop.
- Compare with the simple model under the same split.
- Run the training for a few steps without a graphics card.
