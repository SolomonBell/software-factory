---
use: A table is too wide for a phone.
---

1. Ask what people do with the table. That decides, and not the look:
   - compare rows: keep the table, and let it scroll sideways in a box of its own
   - look up one row: show each row as a card, with the column's name before each value
   - only two or three columns matter: put the others behind a button. Never drop them in silence
2. A box that scrolls needs `overflow-x: auto`, `tabindex="0"`, `role="region"` and a name, so that
   people can scroll it with the keyboard too. Something must show that there is more, such as a
   cut column.
3. Keep the first column in view with `position: sticky; left: 0` and a background color, if it
   names the row.
4. `display: block` on a table's rows takes away what a screen reader needs. If you make cards that
   way, put the roles `table`, `row`, `cell` and so on back, or build a list instead.
5. Numbers stay aligned to the right and don't break in the middle.
6. Try a table with one row, with 200 rows, with an empty cell and with a very long word in a cell.
