---
use: The task finds similar texts or searches by meaning.
---

1. Make a small test first: 20 to 50 questions with the texts that a person finds right, also some
   without any right text. Without that, nobody can say if the search is good.
2. Simple search first: by words, with BM25 or TF-IDF. It wins for names, numbers and rare words.
3. A model for meaning turns each text into a list of numbers. Take one that was trained for
   searching and for the languages of the texts. Read its page: some want a certain word in front
   of the question, and another one in front of the text.
4. Long texts: cut them at paragraphs, with a little overlap, and remember which text each piece is
   from. Show each text once in the result.
5. Bring all lists of numbers to length 1, and then compare with the dot product. Save them with
   the name and version of the model. Numbers of two models can't be compared.
6. Up to about 100,000 pieces, comparing with all of them is fast enough and exact. A special index
   comes only after that.
7. Decide first if there is an answer at all, by the likeness or the word score itself. Choose that
   limit with the questions of step 1 that have an answer and those that have none. There is always
   a "most similar" text.
8. Then join both searches by rank, such as 1 / (60 + rank) added up, because their scores have
   different scales. In the word search, only texts that hold a word of the question get a rank.
9. Measure on the test of step 1: is the right text in the first 5, and at which place? Compare
   word search, meaning and both.
10. Only show texts that this person may see, and filter before the search, not after it.
