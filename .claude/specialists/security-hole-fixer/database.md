---
use: Input from strangers ends up in a database query.
---

1. Find every query. Search for the names of the query functions, and for texts with `SELECT`,
   `INSERT`, `UPDATE`, `DELETE`, `WHERE` and `ORDER BY`.
2. For each, follow every part that isn't a fixed text back to where it comes from. Data that was
   saved earlier counts as input too, because a stranger may have written it.
3. Pass values as parameters: `execute("... WHERE name = ?", (name,))`. The sign differs between
   databases, such as `?`, `%s` or `$1`. A `%s` that Python fills in itself isn't a parameter.
4. Names of tables and columns, and `ASC` or `DESC`, can't be parameters. Pick them from a fixed
   list in the code, and refuse everything else.
5. For a list of values, make one sign for each value, and pass the values as parameters. Decide
   what an empty list means before it reaches the database, because `IN ()` is a mistake in many.
6. In `LIKE`, `%` and `_` in the input match anything. If people search for plain text, put a sign
   such as `\` before both and before the sign itself, and name it in the query: `LIKE ? ESCAPE
   '\'`. Some databases find nothing without that. Test with a value that has a `%`.
7. A library that builds queries is safe only where it is used without its own "raw" or "text"
   functions. Look at those places.
8. Test with a value that would change the result if it were run, such as `x' OR '1'='1`. Compare
   the rows that come back. An error message alone doesn't show that the hole is there or gone.
9. Check that the program's database user has only the rights that it needs, and report it if not.
