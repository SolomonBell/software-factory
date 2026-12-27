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

## Check the website

After a launch, and after every merge that updates the website, one command can compare
the website with the app's files. It is for apps without a build step, such as those from
`factory new --kind web`. Wait until Vercel has finished, then run this in the app's
folder with the website's own address:

```sh
git switch main
git pull
factory online https://my-app.vercel.app
```

It checks that the page opens without a login, that its files are online and the same as
yours, and that private files such as the tests can't be opened. What to do with an error:

- **Something differs or isn't online:** Vercel may still be busy, or your folder isn't on
  the newest `main`. Wait a minute, pull and try again. If it stays, look at the newest
  deployment on Vercel.
- **A file can be opened by anyone:** add it to `.vercelignore` and merge that. Files
  that were online may have been read, so replace any password that was in them.
- **The page asks for a login or leads elsewhere:** check that you used the website's own
  address. The longer address of a single deployment asks for a Vercel login, which is right.

[Commands](commands.md#checking-a-website-after-its-launch) explains what it checks and
what it can't see. `/launch-app` uses this command too. It worked for
the first launch, TestIdea.

## Good to know

- **Vercel also makes a preview of each branch** that is pushed, before anyone merges it. With
  Vercel's normal settings, a preview asks for a login to your Vercel account, so strangers
  can't open it. Don't switch that protection off.

- **Anyone with the link can open the app,** so nothing private belongs in it.
- **Undo works for the website too.** Merging the pull request from `/undo-change`
  puts the earlier version back.
- **Test links:** Vercel can add a link to try each pull request before you merge.
  In a private repo on the Hobby plan, it only does this for commits by the
  account's owner. The pictures in the pull request are always there.
- **The factory's own branches** for its log and pictures tell Vercel not to
  publish them.
