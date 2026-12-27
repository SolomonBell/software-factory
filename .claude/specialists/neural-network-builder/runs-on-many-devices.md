---
use: The network must run on a graphics card, on a Mac and on a plain processor, or the training is long.
---

1. Choose the device in one place: `cuda` if it is there, then `mps`, then `cpu`. Move the model
   and each batch to it, and make the optimizer after that.
2. Work out one small batch on the plain processor and on the device, in `eval` mode. The answers
   must agree to about four digits. If not, some step isn't right there.
3. Some steps are missing on `mps`. Then say which one, and let only that run on the processor.
   `mps` has no 64-bit decimal numbers.
4. Out of memory: make the batch smaller first, then add up gradients over several batches, with
   each error divided by their number. Don't keep results with their history: use `loss.item()` for
   sums.
5. Save every few minutes: weights, optimizer, round, the state of the learning rate and of the
   random numbers, the best validation score so far and the count for stopping early. Otherwise a
   worse round replaces the best one after a restart. Save only what `weights_only=True` can load
   again. Write to a new file and then rename it, so that a stop never leaves half a file.
6. Try it: stop the training in the middle, go on, and compare with one that ran through.
7. Load with `map_location`, so that what was trained on a card opens on a plain processor.
8. Equal seeds don't give equal results on different devices. Compare scores with their spread, and
   not digit by digit.
9. Work that takes hours runs only if the owner knows about it. First measure one round, and say
   how long the whole takes.
