---
use: There are few pictures, such as under a few hundred for each class.
---

1. Set the test pictures aside first, by person, place or day. With few, repeat the whole split
   several times and give the spread.
2. Simplest way first: let a trained network turn each picture into its list of numbers, without
   its last layer, and train a linear model on those. It takes minutes on a plain processor, and is
   often the best with few pictures.
3. Work out these numbers once and save them, with the name of the network and of the preparation.
   They can't be used with random changes of the pictures.
4. Only if that isn't enough, train the last part of the network too, with a learning rate about
   ten times smaller, and stop when the validation score falls.
5. Random changes that keep the label true: a small turn, a cut, brightness, a mirror. Look at 20
   changed pictures, and ask if you would still give the same label.
6. Look for shortcuts: if all pictures of one class have the same background, light or camera, the
   model learns that. Cover the object, and see if the answer stays. Then it doesn't look at the
   object.
7. More pictures of the rare or often confused class help more than a larger network. Say in the
   report which ones.
