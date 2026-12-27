---
use: A program that does several things at once gives wrong results, hangs or crashes sometimes.
---

1. Draw what the two do step by step next to each other, and look for the order that gives the
   wrong result.
2. Make that order happen every time, in a test: let one wait at the bad place until the other is
   done, with a barrier or an event. A pause in place of that is only luck. Give this wait a short
   time limit, and go on after it. After the repair the other one can't get in, and the test would
   hang.
3. Use the tool that finds races, if the language has one: `-race` in Go, `-fsanitize=thread` in C
   and C++. Rust needs the nightly compiler with `rust-src`, and the standard library built with
   the same check: `RUSTFLAGS=-Zsanitizer=thread cargo test -Zbuild-std --target TARGET`, with this
   computer's target.
4. Wrong results: something shared is read and written in several steps. Best is not to share it.
   Otherwise one lock around the whole of "read, decide, write", and the same lock wherever it is
   touched.
5. It hangs: let the program show where each worker stands, such as with `py-spy dump` or
   `faulthandler` in Python, or a debugger. Two that wait for each other need one fixed order of
   the locks. One that waits for a message that never comes needs an end mark for each worker, or a
   time limit.
6. A lock for threads protects nothing between processes. On one computer, use the language's lock
   for processes, or a file lock that the system gives back when its owner ends, such as `flock`.
   Its empty file may stay. Don't delete it, or two can hold the lock at once. Between computers,
   use the database. A file that only one can create stays behind when its owner crashes, and then
   locks out everybody.
7. In async code, each `await` is a place where others go on. What you checked before it may not be
   true any more afterwards.
8. Repeat the test at least 1,000 times, or for some minutes, on a busy computer. Say how often the
   old one failed under the same conditions.
