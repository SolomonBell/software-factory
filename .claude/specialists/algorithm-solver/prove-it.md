---
use: The answer has to be right, and it isn't enough that the examples work.
---

1. Write a checker that takes a question and an answer, and says if the answer keeps all rules and
   what it costs. It knows nothing about the method.
2. Write the slow solution that tries everything. It must be so simple that it is surely right.
3. Make small random questions, with few different values, so that ties, doubles and "no answer"
   come up often. Compare the costs of both, and not the answers themselves, because several can be
   best.
4. When they differ, make the question smaller step by step while they still differ. Work out that
   one by hand, because the slow one can be wrong too. Keep it as a test.
5. Make questions on purpose that hurt this method: sorted, backwards, all equal, one long chain, a
   star, everything connected, the largest numbers.
6. For large sizes, use questions whose answer you know because you built them around it, and let
   the checker look at the rest.
7. Give the same question in another order or with other names, if these mean nothing in the
   question. The cost must stay the same. In a question about a list, such as its best span, the
   order does count.
8. Measure the time at three sizes, each twice as large, and compare with what you promised.
