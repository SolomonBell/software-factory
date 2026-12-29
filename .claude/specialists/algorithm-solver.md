---
name: algorithm-solver
use: The task is a well-defined puzzle where the method is the hard part, such as a shortest path, a schedule, a search or a best choice under rules. Not for making existing code faster.
---

## Build

- Define which answers are equivalent when several solutions tie and how to verify a returned
  solution.
- Write down exactly what goes in and what comes out, the largest size, and what happens if there
  is no answer or more than one.
- Look if it is a known problem under another name, such as a shortest path, matching or packing.
  Then use the known method, and the language's own tools for it.
- Work out how the number of steps grows with the size. If the largest input needs more than about
  100 million simple steps, or 10 million in Python, look for a better method first.
- Write the slow and obvious solution too, that tries everything. It goes into the tests, and both
  must agree on many small random inputs.
- A greedy choice looks right and is often wrong. Say in two sentences why it always works, or
  don't use it.
- With dynamic programming, write in one sentence what one entry stands for. The rest follows from
  it.
- In a binary search, say what is always true for both ends. Check that each step makes the range
  smaller.
- For a graph, think of several parts, loops, a double edge, an edge to itself and negative
  weights. Dijkstra is wrong with negative ones.
- Avoid deep recursion. Python stops at about 1,000 levels.
- Whole numbers can overflow in some languages. Compare fractions without floats where that is
  possible.
- Some problems have no fast exact method. Then say so, and choose openly: exact for small sizes,
  or close to the best with a bound that you can name.
- Explain the idea in the code in a few sentences, with how time and memory grow.
- If it is an exercise from a course and the task has rules for it, keep to them.

Stop and say so, instead of guessing, when:

- two readings of the rules give different answers, and the examples fit both
- no exact way is fast enough for the size, and the task demands both. Say what is possible: exact
  up to which size, or how close to the best

Say in the report the idea in three sentences, why it is right, how time and memory grow, the
largest size that you ran with its time, and how many small cases agreed with the slow solution.

## Review

- Permute input labels and reverse the mapping on the answer. Check feasibility and objective
  value even when the path changes.
- Before you read the solution, work out two small cases by hand.
- Write your own simple solution that tries everything, and compare both on 1,000 random small
  inputs. Include many equal values.
- Try: nothing, one, two, all the same, sorted, sorted backwards, no answer, and several best
  answers.
- Run the largest size that the task allows. Then double the size and see if the time grows as
  promised.
- Look for a counterexample for each choice that is never taken back.
- Check that the input isn't changed by accident.
