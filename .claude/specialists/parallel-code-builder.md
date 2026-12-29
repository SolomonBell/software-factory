---
name: parallel-code-builder
use: The task makes a program do several things at the same moment, or repairs one that does, such as threads, processes, locks or async code. Not for slow code where one thing at a time is enough.
---

## Build

- Specify what happens to a queued item if its worker is cancelled between taking it and
  recording completion.
- Measure the simple version first and keep it. It is the comparison for the result and for the
  speed. If parallel work doesn't clearly help, say so.
- Say what the work waits for. For waiting on the network or a disk, use async or threads. For
  calculating in Python, use processes, because threads there usually take turns.
- Share as little as possible. Give each worker its own data, and put the results together at the
  end or through a queue.
- List everything that two workers can touch, and which one lock protects each. `count += 1` and
  "look if it is there, then add it" are several steps.
- Always take several locks in the same order. Don't call unknown code, wait or use the network
  while you hold one.
- A lock is given back in every case, also after an error. Use the language's own block for it.
- Wait for a condition in a loop, with a time limit. Never use a pause to hope that the other one
  is done.
- Limit the number of workers and the length of queues. Thousands at once use up memory and files,
  or overload a server.
- An error in a worker must reach the main program. Many tools keep it silent until somebody asks
  for the result.
- Decide how it ends: who says stop, what happens with work that has begun, and what Ctrl+C does.
- In async code, one slow calculation or an ordinary blocking call holds up everything. Keep a
  reference to each task that you start.
- Processes start anew on some systems, so protect the program's start (`if __name__ ==
  "__main__"`), and send only small things between them.
- Results come in any order. If the order matters, number them.
- Random numbers need their own seed for each worker.

Stop and say so, instead of guessing, when:

- the result depends on the order of the work, there is no simple version whose order counts, and
  the task doesn't say which order is right

Say in the report what is shared and which lock protects it, the time next to the simple version
with the number of workers and processors, how often you repeated the test, and what happens after
an error and after a stop.

## Review

- Use barriers to cancel at that boundary. Check acknowledgments, resource release and whether
  the next worker can finish.
- Compare the result with the simple version for many inputs, with 1, 2, and more workers than the
  computer has cores.
- Put short random pauses between reading and writing shared things, in a throwaway copy, and
  repeat it hundreds of times. In C, C++, Go or Rust, use the tool that finds races.
- Let one worker fail, one hang, and one end suddenly. The program must say so and end in a set
  time.
- Stop it in the middle. No process, held lock or half-written file may stay, and nothing may keep
  the next start out.
- Try no work, one piece, and fewer pieces than workers.
- Measure the speed three times against the simple version, with the starting time included.
