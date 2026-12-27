---
use: People get a link by email, such as to reset a password or to confirm an address.
---

1. Always give the same answer, "If this address is known, we have sent a link", with the same
   status and in about the same time. Send the email after the answer.
2. The token comes from the secure generator, with at least 128 bits. Save only its hash, with
   whose it is, what it is for and when it ends.
3. It ends after about an hour at the latest, after it was used, and when a newer one is made.
4. Opening the link changes nothing, because email programs open links by themselves to check them.
   Only the button on the page does.
5. Use it up in one step that checks everything: `UPDATE ... SET used = now WHERE hash = ? AND
   purpose = ? AND ends > now AND used IS NULL`, in one transaction with the change. Go on only if
   one row changed. Whose account it is comes from that row, and never from the request.
6. Afterwards, end all sessions of this person, and tell them by email that the password was
   changed. Don't sign them in without a second factor if they have one.
7. Build the address from the settings. Send `Referrer-Policy: no-referrer` on that page, and load
   nothing from outside there.
8. Limit how many emails go to one address and how many one sender can ask for.
9. To change the email address: ask for the password, confirm the new address with a link, and tell
   the old one.
10. Test: used twice, too old, for another purpose, for another person, two at the same moment, and
    an unknown address.
