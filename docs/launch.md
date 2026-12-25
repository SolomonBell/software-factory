# Putting an app online

The factory can put a web app on the internet, so you can open it on your phone. It
uses [Vercel](https://vercel.com), which is free for personal projects. On the free
Hobby plan, an app that goes over a limit is paused and not billed.

## Once

1. Create a Vercel account on the **Hobby** plan. Don't add a card.
2. Connect Vercel in Claude's connector settings.

## For each app

1. Give Vercel access to the app's repo at
   [github.com/settings/installations](https://github.com/settings/installations),
   under Vercel.
2. Tell Claude Code `/launch-app` with the repo. It checks that the app works and is
   safe to share, and shows you what it looks like.
3. Say yes. It puts the app online, checks the website and sends you the link.

The first launch always needs your yes, and the night run can't start one. After
that, the website changes each time you merge a pull request. So a merge is also
your yes to the new version.

## Good to know

- **Anyone with the link can open the app,** so nothing private belongs in it.
- **Undo works for the website too.** Merging the pull request from `/undo-change`
  puts the earlier version back.
- **Test links:** Vercel can add a link to try each pull request before you merge.
  In a private repo on the Hobby plan, it only does this for commits by the
  account's owner. The pictures in the pull request are always there.
- **The factory's own branches** for its log and pictures tell Vercel not to
  publish them.
