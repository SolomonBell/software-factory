# Example: which packages have a newer version?

A package is a ready-made piece of code that other programs use. Its authors keep repairing and changing
it, so the version you have gets old. This small program takes a list of packages, asks an online
service for the latest version of each, and says which ones are behind.

**It changes nothing.** It only reads and prints. You decide what to do.

This example isn't from npm, and npm has nothing to do with it. It was built with the help of one of the
factory's [specialists](../../docs/specialists.md#the-list), the service connector.

## What an online service is

An online service is a program on somebody else's computer that answers over the internet. A website
answers with pages for people. A service like this one answers other programs, with plain data.

The service here is a **registry**, a public directory of packages. [npm](https://www.npmjs.com) runs the
one for the language JavaScript. The program asks "what is the latest version of `lodash`?", and
the registry sends back a short text with the answer. It costs nothing and needs no account.

## Try it

You need Python 3.11 or newer and the internet, and nothing else. **Whoever asks the registry agrees to
its [terms](#the-rules-of-the-registry), and must be at least 13 years old.**

Use the main folder of this repo. This asks for the six packages in the file `packages.txt`:

```sh
python examples/newer-versions/newer.py --list examples/newer-versions/packages.txt
```

This is what came out on December 27, 2026. Your answer will differ when newer versions are out:

```text
lodash 4.17.20: behind by a small step. The latest version is 4.18.1.
@types/node 20.1.0: behind by a big step. The latest version is 26.6.12.
express 4.18.2: behind by a big step. The latest version is 5.3.0.
react 18.2.0: behind by a big step. The latest version is 19.3.1.
minimist 1.2.5: behind by a small step. The latest version is 1.2.8.
left-pad 1.3.0: up to date.

In the list: 6. 3 behind by a big step, 2 behind by a small step, 1 up to date.
```

You can also name the packages yourself, each with an `@` and the exact version you have:

```sh
python examples/newer-versions/newer.py lodash@4.17.20 @types/node@20.1.0
```

In a file, write one per line. Empty lines and lines that start with `#` are skipped. At most 100
different packages are allowed at once. Ctrl+C stops the program.

In PowerShell on Windows, put quotes around a name that starts with `@`, like `"@types/node@20.1.0"`.
Windows and Mac weren't tried.

## What the answers mean

A version has three numbers, such as 4.17.20. By the common rules on [semver.org](https://semver.org),
they tell how much has changed:

| Answer | What it means |
| --- | --- |
| behind by a big step | The first number changed, or the second one for a version that starts with 0. The authors may have changed how the package is used, so read their notes first |
| behind by a small step | Something else changed. By the rules, your program should still work with it. Not all authors keep to them |
| up to date | You have the latest version |
| newer than the latest | Your version is higher than the one that npm calls the latest |
| unclear | npm names only a test version as the latest. The program can't tell if there is a newer finished one |

The numbers are compared as numbers, so 1.10.0 is newer than 1.9.0. A test version, such as
2.0.0-beta.1, comes before the finished 2.0.0, and never counts as a newer finished one.

## If a package gets no answer

The others still get theirs. The line says what happened:

| What it says | What to do |
| --- | --- |
| "The registry doesn't know this package..." | Check the spelling. Private packages aren't found either |
| "The registry can't be reached..." | Check your internet connection |
| "Python couldn't check that this is really the registry..." | Check the clock of your computer. On a Mac, Python may first need its program "Install Certificates" |
| "The answer took too long..." | Try later. The program gives up after 10 seconds of silence, or when the content takes more than 20 |
| "The answer was cut off or damaged on the way..." | Try again |
| "The answer wasn't in the format JSON..." | JSON is the format in which the registry writes. In a cafe or a train, sign in to the wifi first |
| "The answer pointed to another address..." | The same. The program never follows such an answer |
| "The registry got too many requests..." | Wait as long as the line says |
| "The registry has a problem of its own..." | Try later. You can't repair this |
| "The answer didn't have the expected content..." | Try again. If it stays, the registry may have changed |
| "The registry refused the request..." | The same |
| "The answer was far too large..." | The same. The limit is 5 MB |
| "The version is missing..." | Write the name, an `@` and the version |
| "This isn't a package name that the program can ask for..." | Check the spelling. Nothing was sent |
| "Write one exact version..." | Write 4.17.20, and not `^4.17.0` or `latest`. Nothing was sent |

After "too many requests" and problems of the registry, the program tries once more by itself. It
waits 2 seconds, or as long as the registry asks. If that is more than 10 seconds, it leaves it to you.

For other programs, it ends with the code 0 if every package got an answer, 1 if one didn't, 2 if the
call was wrong, and 130 after Ctrl+C.

**Tried for real:** the list above, and a made-up package. The other problems were only tried with a
small stand-in for the registry on one computer.

## The rules of the registry

These pages were read on December 27, 2026. Read them yourself before you build something larger,
because npm can change them:

- [Terms and licenses](https://docs.npmjs.com/policies/terms) names the terms for each part of npm.
- [Open-source terms](https://docs.npmjs.com/policies/open-source-terms), last changed on March 10, 2022,
  are the ones for the free registry. Other programs than npm's own may use it.
  They forbid an "unreasonable volume of requests". The only number is that five million a month are
  never reasonable, but many fewer can be too many as well.
- [The page about crawlers](https://docs.npmjs.com/policies/crawlers) is for programs that read npm's
  website. It allows them 1 request per second.

The address of the registry is described in
[npm's documentation](https://github.com/npm/registry/blob/main/docs/REGISTRY-API.md).

So the program asks for one package at a time and waits a second in between, although npm names no such
number for the registry. It never asks the website. The answers also contain names and email addresses
of people. The program doesn't use, show or save them.

## What leaves your computer

- **The names of the packages.** The versions you have aren't sent. If the name of a private package is a
  secret, leave it out of the list.
- **The name of the program,** `newer-versions-example/1`.
- **Your internet address,** as with every website you visit.

## What it doesn't do

- It doesn't install, update or save anything.
- It doesn't read a `package.json`, the file where a JavaScript project lists its packages. It
  doesn't understand ranges such as `^4.0.0` either.
- It doesn't look for security holes, and doesn't know if an update will work for you.
- It doesn't look at all versions. The latest one is what the authors marked as `latest`, and
  `npm install` takes the same. It isn't always the highest number.
- A few very old packages have names that it doesn't accept, for example with a `!`.
