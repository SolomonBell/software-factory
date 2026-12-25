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

// Prints problems as they happen, so they are seen even if a later step fails.
function report(tab, view) {
  const print = (problem) => console.error(`error on the page (${view}): ${problem}`);
  tab.on("pageerror", (error) => print(error.message));
  tab.on("console", (message) => message.type() === "error" && print(message.text()));
  tab.on("requestfailed", (request) => print(`could not load ${request.url()}`));
  tab.on("response", (response) => {
    if (response.status() >= 400) print(`${response.status()} for ${response.url()}`);
  });
}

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
      report(tab, view);
      await tab.goto(address, { waitUntil: "load" });
      await run(tab);
      // A phone zooms out on a page that isn't made for it, so ask what it shows.
      const { width, height } = await tab.evaluate(() => ({
        width: Math.round(visualViewport.width),
        height: Math.round(visualViewport.height),
      }));
      const full = await tab.evaluate(() => document.documentElement.scrollHeight);
      const path = join(folder, `${name}-${view}.png`);
      // The window keeps its size, so the layout stays the one people get.
      await tab.screenshot({
        path,
        fullPage: true,
        clip: { x: 0, y: 0, width, height: Math.min(Math.max(full, height), MAX_HEIGHT) },
      });
      console.log(path);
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
