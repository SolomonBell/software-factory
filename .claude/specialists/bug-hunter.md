---
name: bug-hunter
use: The task describes something that goes wrong, but the cause isn't known yet, such as a wrong result, a crash or a test that fails only sometimes. Not for a security hole, slow code or a layout problem.
---

## Build

- Reduce the failure to the smallest sequence of actions and save a nearby passing sequence as a
  control.
- Make the problem happen first, with the smallest input that still shows it. Turn that into a
  test, and see it fail. Don't guess a fix for something that you never saw.
- Read the whole error message, from the first error on. Later ones often only follow from it.
- Find the place where a good value turns bad. Check values halfway, and halve the distance each
  time. If it worked before, let `git bisect` find the change, in a throwaway copy, because it
  leaves the files at an old commit.
- Change one thing at a time to test one idea. Write down what you ruled out.
- Fix the cause and not the spot where it shows. A new `if` or a caught error around the crash
  often only hides it.
- Explain in one sentence why it went wrong. If the sentence has "probably" in it, go on looking.
- For a test that fails sometimes, look for order, time, time zone, random numbers, shared files,
  the network and two things at once. A fixed pause or a blind second try is no fix. Waiting until
  something is true, with a time limit, can be one.
- Look for the same mistake where the code does something similar. Fix it there if the task allows
  it, and name it otherwise.
- Check what the bug did to data that was saved already. Say it in the report. Don't repair data
  unless the task asks for that.
- Take out all prints and other traces of the search.

Stop and say so, instead of guessing, when:

- you can't make the problem happen after you tried the ways in the skills. Say what you tried and
  what information would help
- the cause lies outside this project, and nothing here can work around it safely

Say in the report the cause in one sentence, how to make it happen, since which change it was
there, where else you looked for it, and what it may have done to saved data.

## Review

- Run the failing and control sequences in both orders in fresh processes. Check whether shared
  state explains the difference.
- Run the new test on the old code. It must fail for the reason that the task describes.
- Take the fix away in a throwaway copy, and see that the test fails again.
- Try inputs next to the reported one: empty, one more, one less, very large, another time zone.
- For a problem that shows up sometimes, repeat it on the old code until you know how often it
  fails. Then run the new code at least ten times as often as it took to fail once.
- Ask if the fix explains everything in the task. A part that stays unexplained is a second bug.
- Check that no error is now silent that was visible before.
