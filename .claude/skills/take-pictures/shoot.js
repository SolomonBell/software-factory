// Takes pictures of a page as a phone and as a computer show it.
// Usage: node shoot.js PAGE FOLDER [NAME] [STEPS]

const { mkdirSync, readFileSync } = require("node:fs");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

const PHONE = { width: 390, height: 844 };
const COMPUTER = { width: 1280, height: 800 };
const VIEWS = [
  { name: "phone", viewport: PHONE, colorScheme: "light", isMobile: true },
  { name: "phone-dark", viewport: PHONE, colorScheme: "dark", isMobile: true },
  { name: "computer", viewport: COMPUTER, colorScheme: "light" },
];
const MAX_HEIGHT = 2400; // A longer page is cut off here, so the picture stays readable.

async function main(page, folder, name = "page", steps) {
  const address = /^https?:/.test(page) ? page : pathToFileURL(resolve(page)).href;
  const AsyncFunction = (async () => {}).constructor;
  const run = new AsyncFunction("page", steps ? readFileSync(steps, "utf8") : "");
  mkdirSync(folder, { recursive: true });
  const browser = await chromium.launch();
  try {
    for (const { name: view, ...options } of VIEWS) {
      const context = await browser.newContext({ ...options, deviceScaleFactor: 2 });
      const tab = await context.newPage();
      const problems = [];
      tab.on("pageerror", (error) => problems.push(error.message));
      await tab.goto(address, { waitUntil: "load" });
      await run(tab);
      const { width, height } = options.viewport;
      const full = await tab.evaluate(() => document.documentElement.scrollHeight);
      await tab.setViewportSize({
        width,
        height: Math.min(Math.max(full, height), MAX_HEIGHT),
      });
      const file = join(folder, `${name}-${view}.png`);
      await tab.screenshot({ path: file });
      console.log(file);
      for (const problem of problems) console.error(`error on the page: ${problem}`);
      await context.close();
    }
  } finally {
    await browser.close();
  }
}

const [page, folder, name, steps] = process.argv.slice(2);
if (!folder) {
  console.error("usage: node shoot.js PAGE FOLDER [NAME] [STEPS]");
  process.exit(1);
}
main(page, folder, name, steps).catch((error) => {
  console.error(`error: ${error.message}`);
  process.exit(1);
});
