---
use: It isn't known yet where the mistake is, or the crash comes only sometimes.
---

1. Build with `-g -O1 -U_FORTIFY_SOURCE -fno-omit-frame-pointer -fsanitize=address,undefined`, and
   run what crashes. If it prints only "buffer overflow detected" without a place,
   `-U_FORTIFY_SOURCE` is missing, also in the build for Valgrind. Set
   `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`, or the program goes on after a mistake.
2. Read the first message from top to bottom: what kind, where it was touched, where the memory was
   given out, and where it was freed. The mistake is mostly in how these fit together.
3. "heap-buffer-overflow": compare the length that was asked for with the one that was used.
   "heap-use-after-free": who still had a pointer? "stack-use-after-return": a local variable was
   given away, and older compilers find it only with
   `ASAN_OPTIONS=detect_stack_use_after_return=1`. "SEGV" at an address near 0: a `NULL` that
   nobody checked.
4. Nothing found, but wrong values: look for ones that were never set, with Valgrind
   `--track-origins=yes` on a build without `-fsanitize`, or with `-fsanitize=memory` in Clang.
5. Only sometimes, and the program uses threads: `-fsanitize=thread`, in a build of its own,
   because it can't be joined with the address check.
6. Make the input smaller until it just still happens. Save it as a test.
7. For a program that reads files or messages, let a tool make random input for some minutes, such
   as libFuzzer in Clang. Each crash becomes a test.
8. A tool finds only what ran. Say which parts of the code no test reaches.
