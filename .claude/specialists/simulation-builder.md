---
name: simulation-builder
use: The task imitates something from the real world step by step or by chance, such as movement, a queue, an epidemic or many games. Not for a model that learns from data.
---

## Build

- Keep independent random streams for unrelated processes when comparing policies. Record how
  each replication is seeded.
- Write down what is imitated, what is left out, and which question it should answer. Leave out
  what doesn't change the answer.
- List each number that goes in with its unit and source. Mark guesses as guesses. Use one set of
  units inside, and put the unit in the name, such as `speed_m_s`.
- Start with a case whose answer is known, such as a fall without air or a queue with a formula. It
  becomes a test.
- Find what must always stay true, such as the total energy, the number of people or no negative
  amounts. Check it during the run.
- For movement and similar things, halve the time step. If the result changes noticeably, the step
  is too large or the method is wrong. Simple Euler steps gain or lose energy, so use a better
  method for swinging or circling things.
- When many things affect each other, such as people or cells, work out all changes from the old
  state first, unless the order is part of what is imitated. A method for movement has its own
  order. Keep to that.
- With chance, one run says nothing. Run many, and give the middle and the spread. The error
  shrinks only with the square root: four times the runs, half the error.
- Use one random generator with a seed that is saved with the result. Parallel runs need different
  streams.
- Compare two options with the same random numbers. Then smaller differences become visible.
- If the question is about the long run, leave out the start, until the numbers have settled. If it
  is about one whole day, the empty start belongs to it.
- In a simulation of events, sort by time and break ties by a fixed rule.
- Keep the calculation apart from the drawing. A slow screen must not change the result.
- If the conclusion turns around within the sensible range of a guess, give both answers, and say
  what has to be measured.
- Say in the report what the result depends on most, and that it is an answer about the model and
  not a promise about the world.

Stop and say so, instead of guessing, when:

- the task's question needs something that can't be imitated with what is known, not even with a
  sensible range for each guess

Say in the report too how many runs there were, how wide the result spreads, which known case it
reproduces and how closely, and which numbers are guesses.

## Review

- Disable one random component. Check that an unrelated stream produces the same sequence and a
  deterministic case matches hand calculation.
- Work out a small case by hand, or with a formula, and compare.
- Run with half the time step and with double the number of runs. The answer must nearly always
  stay within its stated error. If tiny changes grow large, as in weather, compare averages and not
  single paths.
- Try the ends: nobody, one, zero speed, chance 0 and 1, no time, and a very long time.
- Check at each step what must always stay true.
- Same seed, same result. Another seed, a result that is nearly always within the stated spread.
- Change each guessed number by a tenth, and see if the conclusion still holds. If not, the report
  must say so.
- Check the units in three formulas.
