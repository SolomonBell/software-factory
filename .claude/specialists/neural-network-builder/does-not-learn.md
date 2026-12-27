---
use: The network trains, but its error stays high, jumps or is not a number.
---

1. Take ten examples and switch off everything that adds chance or holds back: dropout, random
   changes, weight decay. Train until the error is near zero. If it isn't, the mistake is in the
   code or the data, and more training won't help.
2. Look at one batch as the network gets it: shapes, smallest and largest value, average, and
   whether input and answer belong together after shuffling.
3. After one step, print the size of the gradients for each layer, and how much its weights moved.
   A gradient of `None`: the layer is cut off, for example by `detach`. Zero: its units are always
   off or at their limit. Gradients, but weights that don't move: the optimizer got the wrong
   parameters. Very large: lower the learning rate or limit them.
4. Not a number: find the first step at which it happens. Usual causes are a learning rate that is
   too high, a logarithm of 0, a division by 0, or gaps in the data. In PyTorch,
   `torch.autograd.set_detect_anomaly(True)` names the place, but is slow.
5. Try learning rates from 0.00001 to 0.1 in steps of ten, for a few hundred steps each. Take one
   that falls fast without jumping.
6. Error falls in training, but not in validation: the network learns by heart. More data, a
   smaller network or an earlier stop help. A bigger network doesn't.
7. Both stay high: the network is too small, trains too short, or the input doesn't hold the
   answer. The simple model tells which.
8. Validation better than training is normal with dropout. If it is much better, look for the same
   rows in both parts.
9. Change one thing at a time, and write down each try with its result.
