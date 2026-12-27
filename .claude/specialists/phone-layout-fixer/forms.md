---
use: People type or choose something on the page.
---

1. Pick the keyboard for each field: `type="email"`, `type="tel"`, `type="url"`, and
   `inputmode="numeric"` or `inputmode="decimal"` for numbers. Use `type="number"` only for real
   amounts, and not for codes, because it can drop zeros at the start.
2. Set `autocomplete`, such as `name`, `email`, `one-time-code` or `new-password`, so that nobody
   types what the phone knows. Set `autocapitalize="none"` for names of users and codes.
3. Text in fields is at least 16 pixels large, also in `select` and `textarea`.
4. One column. The label stands above its field, not inside it.
5. The button that sends the form is in the page's normal flow. A bar that is fixed at the bottom
   can cover the field that somebody types in.
6. A message about a mistake stands at the field, and the page moves to the first one.
7. Make the window 350 pixels high, as if the keyboard was open. Tap each field, and fill in the
   whole form once by touch only.
