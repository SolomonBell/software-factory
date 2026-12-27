# Example: a real memory mistake in an old C library

cJSON is a small, much-used library that reads JSON, a common format for data. One function of its
old version 1.7.10 touches memory that doesn't belong to it. Here you can see the mistake happen,
and see it gone after a small repair.

> **Never use this old version in a real program.** It is here only to learn from. The makers
> repaired the mistake long ago. If you need cJSON, take the newest version from
> [its own page](https://github.com/DaveGamble/cJSON).

It was built with the help of the C memory fixer, one of the factory's
[specialists](../../docs/specialists.md#the-list).

## What a memory mistake is

Think of a computer's memory as a long row of small boxes with one byte in each. A plain letter is
one byte. A program asks for as many boxes as it needs, and must use only those. The boxes after them
belong to something else.

In C, a text ends with a box that holds a zero, the **end mark**. So the text `abc` needs four boxes.
Nothing else says where the text ends. If a function steps over the end mark, it goes on in boxes
that aren't its own, and C doesn't stop it. That is a memory mistake. Often nobody notices, because
the program seems to work.

It matters, because the text can come from somebody else, for example over the internet. Then a
stranger can choose a text that makes the program crash, read what it shouldn't, or change something
that belongs to another part.

## The mistake

The function `cJSON_Minify` makes a JSON text shorter. It takes out spaces and comments, and leaves
alone what is between quotes. It works in the same memory that it was given. There were three ways to
step over the end mark:

| The text ends | Smallest example | What the old version did |
| --- | --- | --- |
| before the closing quote | `"` | It copied the end mark as if it were the quote, and went on behind it |
| after a backslash between quotes | `"\` | A backslash belongs together with the next letter. Here, that was the end mark |
| before `*/`, the end of a comment | `/*` | It skipped two letters for the `*/` that wasn't there |

The cause is the same each time: **a loop also stops at the end mark, but the code after it takes for
granted that it found the letter it was looking for.**

The repair is in [`minify.patch`](minify.patch), a list of the changed lines. Before each of the three
steps, the function now looks whether the text is over. If so, it stays at the end mark. It keeps
what is there and adds nothing: `"abc` stays `"abc`, and `1 /* abc` becomes `1`.

## How it was found

The task already named the function, so it wasn't a search through the whole library. What was wrong
in it wasn't given. It was found in this order:

1. **A small program calls the function.** It is [`check.c`](check.c). It puts each text into memory
   of exactly the right size. In larger memory, a step too far would stay unseen.
2. **The compiler adds a check to each use of memory.** This is the address check, also called
   AddressSanitizer. It stops the program at the first wrong step.
3. **Texts around each limit were tried,** each one alone: empty, only a quote, no end, a backslash
   as the last letter, and so on. 14 of the 26 texts were bad.
4. **The function was read once from top to bottom** with these messages next to it.

This is the first message for a single quote, shortened:

```text
ERROR: AddressSanitizer: heap-buffer-overflow on address 0x502000000012
READ of size 1 at 0x502000000012 thread T0
    #0 in cJSON_Minify examples/c-memory/cJSON.c:2642
0x502000000012 is located 0 bytes after 2-byte region
```

The text `"` has two boxes: the quote and the end mark. The function read the box right after them.

**Valgrind** is a second tool. It needs no special build, but it is slower. It found the same place,
and also a wrong write, because it goes on after the first mistake:

```text
Invalid read of size 1
   at cJSON_Minify (cJSON.c:2690)
 Address 0x4a7a042 is 0 bytes after a block of size 2 alloc'd
Invalid write of size 1
   at cJSON_Minify (cJSON.c:2700)
```

## Do it yourself on Linux

You need a C compiler, `patch` and Valgrind, which are all free. On Ubuntu or Debian:

```sh
sudo apt install gcc libc6-dev patch valgrind
```

Run all commands in the main folder of this repo, in the same terminal window. What they make goes
into the folder `/tmp/c-memory`, and nothing in the repo changes.

1. Build the check with the old version:

   ```sh
   mkdir -p /tmp/c-memory
   gcc -g -O1 -U_FORTIFY_SOURCE -Wall -Wextra -fsanitize=address,undefined -I examples/c-memory examples/c-memory/check.c examples/c-memory/cJSON.c -lm -o /tmp/c-memory/old
   ```

2. See the mistake. The first command works, and the second one stops with a long message. Its first
   lines are the ones above:

   ```sh
   /tmp/c-memory/old text '{ "a": 1 }'
   /tmp/c-memory/old text '"'
   ```

3. Make a repaired copy, and build the check with it:

   ```sh
   cp examples/c-memory/cJSON.c /tmp/c-memory/cJSON.c
   patch /tmp/c-memory/cJSON.c examples/c-memory/minify.patch
   gcc -g -O1 -U_FORTIFY_SOURCE -Wall -Wextra -fsanitize=address,undefined -I examples/c-memory examples/c-memory/check.c /tmp/c-memory/cJSON.c -lm -o /tmp/c-memory/new
   ```

4. See that the message is gone. The second command tries all 26 texts and shows each one with its
   result:

   ```sh
   /tmp/c-memory/new text '"'
   /tmp/c-memory/new limits
   ```

5. The same with Valgrind. It needs builds without the address check. The first `valgrind` shows the
   mistakes, and the second one shows none:

   ```sh
   gcc -g -O1 -U_FORTIFY_SOURCE -Wall -Wextra -I examples/c-memory examples/c-memory/check.c examples/c-memory/cJSON.c -lm -o /tmp/c-memory/old-plain
   gcc -g -O1 -U_FORTIFY_SOURCE -Wall -Wextra -I examples/c-memory examples/c-memory/check.c /tmp/c-memory/cJSON.c -lm -o /tmp/c-memory/new-plain
   valgrind --leak-check=full --error-exitcode=9 /tmp/c-memory/old-plain text '"'
   valgrind --leak-check=full --error-exitcode=9 /tmp/c-memory/new-plain limits
   ```

6. Try random texts for a minute. 224 is the seed, the number from which they are made. The same seed
   gives the same texts:

   ```sh
   /tmp/c-memory/new seconds 224 60
   ```

7. Compare the old version with the repaired one. With `apart`, each text gets a process of its own,
   so a bad text doesn't end the rest:

   ```sh
   export ASAN_OPTIONS=symbolize=0 UBSAN_OPTIONS=halt_on_error=1
   /tmp/c-memory/old apart random 224 20000 > /tmp/c-memory/old.txt
   /tmp/c-memory/new apart random 224 20000 > /tmp/c-memory/new.txt
   grep -c 'not handled' /tmp/c-memory/old.txt
   grep -v 'not handled' /tmp/c-memory/old.txt | grep -vxFf /tmp/c-memory/new.txt
   ```

   The fourth line counts the texts that the old version didn't handle: 8844. The last one shows each
   result of the old version that the new one doesn't have. It prints nothing.

In the output, a letter outside plain English shows up as its bytes, such as `\xc3\xa9` for `é`. The
brackets `[` and `]` around each text aren't part of it.

## What was tried

"Handled rightly" means here: in memory of exactly the needed size, the address check reports nothing
for this text. For such texts, the repair must change nothing.

| What | Result |
| --- | --- |
| Random texts for 60 seconds with the address check, seed 224 | 36,054,279 texts, no message |
| Every text of up to 6 letters, made of `"` `\` `/` `*` `a`, a space and a line end, in both versions | 137,257 texts. The old version handled 72,554 rightly, and the results are the same |
| 20,000 random texts, seed 224, in both versions | The old version handled 11,156 rightly, and the results are the same |
| All 26 texts around the limits with Valgrind | No message, and no memory left over |
| 100,000 random texts with Valgrind, seed 224 | No message |
| The repaired version built with `gcc -O2` and `clang -O2`, which make faster programs | The same results as with `-O1` |

This was on Ubuntu 24.04 with gcc 13.3, clang 18.1 and Valgrind 3.22.

**Not tried:** Windows, Mac, other kinds of processors, clang's own address check, and the rest of
the library. A tool finds only what ran, so this says nothing about other functions of cJSON.

The repair changes nothing else. For example, both versions take `/*/` for a whole comment, although
its star is used twice. That isn't a memory mistake, so it was left alone.

## Where the files are from

`cJSON.c`, `cJSON.h` and `LICENSE` are unchanged copies of version 1.7.10, made by Dave Gamble and the
cJSON contributors. They have the MIT license, a free one: you may use and change them if its text
stays with them.

The address is `https://raw.githubusercontent.com/DaveGamble/cJSON/v1.7.10/` plus the name of the
file. A checksum is like a fingerprint: if one letter of a file changes, so does its checksum. These
are the SHA-256 checksums:

| File | Checksum |
| --- | --- |
| `cJSON.c` | `a2470214ebeeb3ba196b0d221b77357348603f769343e1ae5be06a6630fa7169` |
| `cJSON.h` | `f1a5e0b21e357eb3abc1de9b2c494410156fe4de323aadb7221fb45b413bcbdc` |
| `LICENSE` | `a36dda207c36db5818729c54e7ad4e8b0c6fba847491ba64f372c1a2037b6d5c` |

To check them yourself:

```sh
sha256sum examples/c-memory/cJSON.c examples/c-memory/cJSON.h examples/c-memory/LICENSE
```
