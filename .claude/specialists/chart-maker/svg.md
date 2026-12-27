---
use: The chart is drawn as an SVG picture, by the project's own code.
---

1. Give it a `viewBox` and no fixed width, so that it grows and shrinks. Letters shrink with it, so
   look at it as wide as on a phone. They should be at least 11 pixels there.
2. Write one function that turns a value into a place, for each axis, and use it for everything.
   The vertical direction is upside down, because 0 is at the top.
3. Make marks at round steps: 1, 2 or 5 times a power of ten. The axis must reach the largest
   value.
4. Protect against a division by zero if all values are the same, or if there is no data. Show a
   sentence in place of an empty chart.
5. Escape names from the data for XML: `&`, `<` and quotes.
6. Put `role="img"` and a `<title>` in the picture that says what it shows. The numbers stand next
   to it as text or as a table.
7. A picture that is loaded with `<img>` can't see the page's colors or letters. Give it its own,
   for light and dark with `prefers-color-scheme`, and a kind of letter that every computer has.
8. Round the places to one or two digits, so that the file stays small and the same data always
   gives the same file.
9. Draw it in a browser and look. Measure two bars, and see that no texts overlap or are cut off at
   the edge.
