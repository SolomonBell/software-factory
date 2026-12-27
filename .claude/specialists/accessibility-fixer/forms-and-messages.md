---
use: The page has a form, or shows messages without loading a new page.
---

1. Each field has `<label for="...">` with the field's `id`. Look in the accessibility tree that
   the name arrives.
2. A group of choices stands in a `fieldset` with a `legend` that holds the question.
3. Say what is needed before people type: the format, and which fields must be filled in. Use the
   word "optional" or "required", and not only a star or a color. Hints belong to the field with
   `aria-describedby`.
4. After a mistake: keep all that was typed, set `aria-invalid="true"` on the field, add the
   message's id to the hint's, as in `aria-describedby="hint error"`, and move the focus to the
   first wrong field. Once it is right, take away only `aria-invalid` and the message's id. The
   hint stays.
5. The message says what is wrong and how to repair it: "Enter a date such as 2026-03-04", and not
   "Invalid input".
6. Messages such as "Saved" go into an element with `role="status"` that is on the page from the
   start and empty. Set its text later. To say the same text twice, empty it first and set it a
   moment later.
7. Use `role="alert"` only for what can't wait. It interrupts.
8. Something that takes long says that it began and that it ended. A picture that spins says
   nothing.
9. Don't send the form when people only choose something in a list.
