---
use: The task sorts texts into kinds, such as topics or spam.
---

1. Write one sentence for each kind that says what belongs to it, and what to do with a text that
   fits two or none. If texts can have several kinds, it is one yes-or-no question for each.
2. Simple model first: counted words and pairs of words, with TF-IDF and a linear model. Add
   counted pieces of 3 to 5 letters if there are many spelling mistakes or long joined words.
3. Fit the word list and the model together in one pipeline, so that cross-validation learns both
   from the training part only.
4. Read the strongest words of each kind. A name, a date, a signature or the kind's own word is a
   leak if it came in with the label or the source, or if new texts won't have it. Then take it
   out, and see how far the score falls. Otherwise it stays: a real invoice says "invoice".
5. Few examples: numbers for whole texts from a trained language model that runs on this computer,
   and a linear model on them. Compare on the same splits.
6. Read 20 mistakes that the model was sure of. Many will be wrong labels or texts that fit two
   kinds. Report how many.
7. Let it answer "not sure" below a limit that you choose with the validation part. Say how many
   texts that are, and how good it is on the rest.
8. Words change over time. Test on the latest texts, and say when the model should be trained
   again.
