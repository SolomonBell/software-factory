---
use: Memory is never given back, is freed twice, or nobody knows who frees it.
---

1. Run it to its normal end with Valgrind `--leak-check=full --show-leak-kinds=all`, or with the
   leak check of the address build. A program that crashes shows nothing useful.
2. Look first at "definitely lost". "Still reachable" at the end is memory that something still
   points to, and often no mistake.
3. For each kind of memory, write one line: who makes it, who frees it, who only borrows it. Put it
   next to the function in the header.
4. For each function that gets something, go through each way out, and check that everything it has
   so far is freed once, except what it hands to its caller or stores. In C, set all pointers to
   `NULL` at the start and free them at one common end, because `free(NULL)` does nothing. What is
   handed on goes into the result first, and its own variable becomes `NULL` before that end.
5. A structure with inner parts gets one function to free it, which frees the inner parts first.
   Copying the structure with `=` copies only the pointers, and then both think that they own them.
6. In C++: `std::unique_ptr` for one owner, `std::vector` and `std::string` for data.
   `std::shared_ptr` only if there really are several owners, and two that point to each other are
   never freed. `new[]` needs `delete[]`.
7. Repeat the work 1,000 times in a loop, on a build without `-fsanitize` and outside Valgrind,
   because those keep freed memory back. Look at the memory. It must stop growing after the start.
8. Don't free something only to calm the tool. If somebody still uses it, the leak becomes a crash.
