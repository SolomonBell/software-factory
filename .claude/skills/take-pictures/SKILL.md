---
name: take-pictures
description: Takes pictures of a web page or app for a pull request, on a phone and a computer. Use from run-task or run-idea when a change can be seen in a browser.
---

# Take pictures for a pull request

The owner may only have a phone at hand. The pictures should be enough to judge the
change without running it.

1. **Choose what to show:** the one to three screens that changed, in the state that
   shows the change, such as after a form was sent. Use made-up example data, never
   real names or anything from the owner's files.
2. **Open the app** the way its README says. A plain page opens straight from its
   file. If the app needs a server, start it on this computer and stop it afterwards.
3. **Take the pictures** into a new folder outside the project:

   ```sh
   node .claude/skills/take-pictures/shoot.js PAGE FOLDER [NAME] [STEPS]
   ```

   PAGE is a file or an address. NAME starts each file name, such as `result`.
   STEPS is a file with JavaScript that uses `page` from Playwright to get the app
   into the right state, such as `await page.fill("#person", "Ada")`. You get
   `NAME-phone.png`, `NAME-phone-dark.png` and `NAME-computer.png`. A very long page
   is cut off at the bottom. Errors on the page are printed. To show what a page looks like
   on paper, put `await page.emulateMedia({ media: "print" })` in STEPS.
4. **Look at every picture.** If something looks wrong, such as overlapping
   text, or the change causes an error on the page, it is a problem in the change. Treat it like a point from the reviewer: go back to the
   builder, and check, push and review the fix.
5. **Put them online.** Record `publish` if you have a run name, then run this in
   the project:

   ```sh
   factory pictures OWNER/REPO N FOLDER/*.png
   ```

   It prints the text for "How it looks" in the pull request. The pictures go to a branch of
   their own, `claude/factory-pictures`. If you may only push the task's branch, leave them
   out and say so.

If no browser is available, leave the pictures out and say so in the pull request.
That is no reason to stop.
