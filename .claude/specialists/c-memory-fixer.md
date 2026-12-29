---
name: c-memory-fixer
use: The task repairs memory mistakes in C or C++, such as a crash from wrong use of memory, a leak, reading past the end of an array or using memory after it was freed. Not for a slow program or for other languages.
---

## Build

- Track which allocations a partially initialized object owns at each early return and where
  cleanup occurs.
- Build the program with `-g -O1 -U_FORTIFY_SOURCE -Wall -Wextra -fsanitize=address,undefined`
  first, and make the mistake happen. Use Valgrind if that doesn't work, on a second build without
  `-fsanitize`. On the first build it finds nothing, even if there is a mistake. Values that were
  never set need Valgrind, or `-fsanitize=memory` in Clang, in a build of its own.
- Read the first message only, and fix that. Later ones often follow from it. The crash is often
  far away from the mistake.
- Say for each piece of memory who owns it and who frees it, once, and write it at the function
  that gives it out.
- Every way out of a function frees what it got, also after an error in the middle. What it hands
  to its caller or stores stays. One common end with `goto` is fine in C. In C++, use
  `std::vector`, `std::string` and `std::unique_ptr` instead.
- A text needs one byte more than `strlen` says, for the end mark. A letter such as é takes more
  than one byte. `strncpy` may leave out the end mark, and `snprintf` tells you if it cut something
  off.
- `sizeof` of an array that was passed to a function is only the size of a pointer. Pass the length
  along.
- Put the result of `realloc` into a second variable. Otherwise the old memory is lost when it
  fails. Pointers into the old place are wrong afterwards.
- `n * size` can overflow and give too little memory. Check it, or use `calloc`. Also watch lengths
  that are negative or without a sign.
- Never give back the address of a local variable.
- `memcpy` must not overlap. Use `memmove` then.
- Setting a pointer to `NULL` after `free` helps only for this one copy of it.
- Don't hide the message with a larger array, an extra `if` or a switched-off warning. Fix the
  wrong length or owner.
- Keep what the program prints and how its functions are called.

Stop and say so, instead of guessing, when:

- no tool and no input shows the mistake, also not with the ways in the skills. Say what you tried
- the repair would change how others call a function, and the task doesn't allow that

Say in the report the cause in one sentence, the first message of the tool before and its silence
after, with which compiler, options and inputs you ran it, and which parts no test reaches.

## Review

- In a local test copy, simulate allocation failure at successive initialization steps. Check
  cleanup and a subsequent successful call.
- Build the old and the new code with the same checks. The old one must show the mistake, and the
  new one nothing.
- Run all tests with the address and undefined checks, and once with Valgrind and full leak search
  on a build without `-fsanitize`, if it is there. Read the output too: some mistakes are only
  printed, and the program still ends with 0.
- Try lengths around each limit: 0, 1, one less, exactly full, one more, and very large.
- Let `malloc` fail at each place in turn, in a throwaway copy. The program must end or go on
  cleanly.
- Read each `return` between getting and freeing.
- Build with another compiler or with `-O2`, and compare the output. A difference points to a
  mistake that is left.
