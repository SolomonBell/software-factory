---
use: It isn't clear which method fits.
---

1. Write the problem without its story: what are the things, what may be chosen, what is forbidden,
   what should be smallest or largest.
2. Look at the largest size, because it says what is allowed within about a second. In a fast
   language: up to about 20 all subsets, 500 three loops, 5,000 two loops, a million with sorting.
   In plain Python: about 16 to 18 all subsets, 200 three loops, 2,000 two loops, some 100,000 with
   sorting and a loop.
3. Look for the pattern:
   - steps from one state to the next with costs: shortest path. All costs equal: breadth first.
     Costs of 0 or more: Dijkstra. Negative: Bellman-Ford
   - things that need others first: topological sorting
   - pairs between two groups: matching. Amounts through a network: flow
   - the best choice made of best smaller choices: dynamic programming
   - "the smallest value for which it works", and larger ones work too: binary search over the
     value
   - a span in a list: two pointers, or sums from the start
   - many questions "are these two connected": union-find
4. Many rules at once, such as a timetable: a solver for such rules may be right, if a free one is
   allowed. Otherwise search with going back: fill the most limited place first, and cut early.
5. Solve three tiny cases by hand, and see if the method gives the same.
6. Say why it is right. For a greedy choice, show that any best answer can be changed into one with
   this choice without getting worse.
7. If no pattern fits, solve it slowly for small sizes, and look at the answers.
