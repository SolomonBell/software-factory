---
use: The file itself is odd: strange letters, broken rows, several files or tables, or an export from a spreadsheet.
---

1. Look at the first and last lines as raw text, before any reader touches them: title lines
   above the header, a total at the end, notes, empty lines.
2. Find out how letters are saved. Try UTF-8 first, and accept another way only if names with
   accents then read right. `Ã©` in place of `é` means that it was read the wrong way once.
3. Find the separator, the quotes and the line endings. Use a real CSV reader, never a split at
   commas, because a comma or a line break can stand inside quotes.
4. Count the fields of each row. Show rows with too many or too few, and don't let the reader
   skip them in silence.
5. Look for the header again in the middle, for two columns with the same name, and for a total
   that looks like a row.
6. For several files, compare the columns, units and formats of each first. Add a column that
   says where a row comes from.
7. An export from a spreadsheet can have damage that can't be repaired: zeros at the start are
   gone, long numbers end in zeros, `MAR1` became March 1. Say so, and ask for the original.
8. A text that starts with `=`, `+`, `-` or `@` can run as a formula when somebody opens the
   clean file in a spreadsheet. Say so if people will do that.
9. Write the clean file in UTF-8, with one header and the columns in a fixed order. Read it
   again and compare it with what you wanted to write.
