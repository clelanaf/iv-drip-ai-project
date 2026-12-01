// Headless verification of the built IV drip page (dist/).
//
// Serves dist/ on localhost, loads the standalone page in Chromium, and
// checks: no console errors, every tab renders, live Python works (metric
// cards, self-test, figures), no horizontal scroll at 390 px, the
// ?selftest mode, and the title block and Contents sidebar (links switch
// tabs and set the address fragment, the section in view is highlighted,
// opening with a fragment displays that panel, Contents is open on
// desktop and collapsed on phones). Saves desktop and mobile screenshots
// for inspection. Exits non-zero on any failure.
//
// Usage: node build-tools/playwright-check.mjs [--shots-dir /tmp/pw]
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const PROJECT_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DIST = path.join(PROJECT_ROOT, "dist");
// Note: the Meta Chromium at /opt/meta-chromium/chrome refuses to start
// under Playwright ("Hatch WebGL domain policy is required for browser
// startup"), so this uses Playwright's own Chromium headless shell
// (installed with: npx playwright install chromium).
const CHROME = undefined;
const shotsDir = process.argv.includes("--shots-dir")
  ? process.argv[process.argv.indexOf("--shots-dir") + 1]
  : "/tmp/pw";
fs.mkdirSync(shotsDir, { recursive: true });

const MIME = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".py": "text/plain",
  ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  ".json": "application/json",
};

function serve() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent(new URL(req.url, "http://localhost").pathname);
      let file = path.join(DIST, urlPath === "/" ? "index.html" : urlPath);
      if (!file.startsWith(DIST)) {
        res.writeHead(403);
        res.end();
        return;
      }
      fs.readFile(file, (err, data) => {
        if (err) {
          res.writeHead(404);
          res.end("not found");
          return;
        }
        res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream" });
        res.end(data);
      });
    });
    server.listen(0, "127.0.0.1", () => resolve(server));
  });
}

// When LOCAL_CDN is set, serve cdn.jsdelivr.net assets from a local mirror
// (downloaded with curl, which can use this VM's egress proxy; headless
// Chromium cannot tunnel through it). Only the asset origin is stubbed:
// the page, its URLs, and the Pyodide runtime are the real ones.
const LOCAL_CDN = process.env.LOCAL_CDN;
const CDN_MIME = {
  ".js": "text/javascript",
  ".mjs": "text/javascript",
  ".css": "text/css",
  ".wasm": "application/wasm",
  ".zip": "application/zip",
  ".json": "application/json",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".ttf": "font/ttf",
};
async function setupLocalCdn(context) {
  if (!LOCAL_CDN) return;
  await context.route("https://cdn.jsdelivr.net/**", async (route) => {
    const rel = new URL(route.request().url()).pathname.replace(/^\//, "");
    const file = path.join(LOCAL_CDN, rel);
    try {
      const data = await fs.promises.readFile(file);
      await route.fulfill({
        status: 200,
        contentType: CDN_MIME[path.extname(file)] || "application/octet-stream",
        body: data,
      });
    } catch {
      await route.abort();
    }
  });
}
const failures = [];
function check(name, ok, detail) {
  console.log((ok ? "PASS " : "FAIL ") + name + (detail ? " :: " + detail : ""));
  if (!ok) failures.push(name);
}

const server = await serve();
const port = server.address().port;
const base = `http://127.0.0.1:${port}/iv-drip/iv-drip-standalone.html`;
let browser;
try {
  browser = await chromium.launch({ executablePath: CHROME, headless: true });

  // --- Desktop ---
  const desktopCtx = await browser.newContext({ viewport: { width: 1280, height: 800 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(desktopCtx);
  const desktop = await desktopCtx.newPage();
  const consoleErrors = [];
  desktop.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  desktop.on("pageerror", (err) => consoleErrors.push("pageerror: " + err.message));
  await desktop.goto(base, { waitUntil: "domcontentloaded" });
  await desktop.waitForSelector("#py-status.ready", { timeout: 120000 });
  check("desktop: Python ready", true);
  await desktop.waitForFunction(
    () => document.getElementById("selftest-output").textContent.includes("checks passed"),
    { timeout: 60000 }
  );
  const selftest = await desktop.textContent("#selftest-output");
  check("desktop: live self-test passes", selftest.includes("24 of 24 checks passed"), selftest.trim().split("\n").pop());
  check("desktop: no console errors", consoleErrors.length === 0, consoleErrors.slice(0, 3).join(" | "));

  const metric = async (id) => (await desktop.textContent("#" + id)).trim();
  check("desktop: drop volume is a number", /^\d+\.\d+$/.test(await metric("m-tate-volume")), await metric("m-tate-volume"));
  check("desktop: drops/min is a number", /^\d+\.\d+$/.test(await metric("m-tate-drops-min")), await metric("m-tate-drops-min"));
  check("desktop: flow rate is a number", /^\d+\.\d+$/.test(await metric("m-flow-rate")), await metric("m-flow-rate"));
  check("desktop: Reynolds number is a number", /^\d+$/.test(await metric("m-flow-re")), await metric("m-flow-re"));
  const tateRows = await desktop.$$eval("#tate-table tbody tr", (rows) => rows.length);
  check("desktop: comparison table has 7 rows", tateRows === 7, String(tateRows));
  const deckRows = await desktop.$$eval("#deck-table tbody tr", (rows) => rows.length);
  check("desktop: deck validation table has 7 rows", deckRows === 7, String(deckRows));
  const mfrRows = await desktop.$$eval("#mfr-table tbody tr", (rows) => rows.length);
  check("desktop: manufacturer validation table has 6 rows", mfrRows === 6, String(mfrRows));
  const tateSvg = await desktop.$eval("#fig-tate", (el) => el.querySelector("svg") !== null);
  const flowSvg = await desktop.$eval("#fig-flow", (el) => el.querySelector("svg") !== null);
  check("desktop: Tate figure rendered", tateSvg);
  check("desktop: flow figure rendered", flowSvg);

  // Every tab renders.
  const tabs = ["tab-app", "tab-theory", "tab-python", "tab-comparison", "tab-performance", "tab-readers", "tab-sources", "tab-tests"];
  for (const tab of tabs) {
    await desktop.click(`nav.tabs button[data-tab="${tab}"]`);
    await desktop.waitForTimeout(300);
    const visible = await desktop.$eval("#" + tab, (el) => {
      const style = getComputedStyle(el);
      return style.display !== "none" && el.textContent.trim().length > 100;
    });
    check("desktop: tab renders: " + tab, visible);
  }
  await desktop.click('nav.tabs button[data-tab="tab-app"]');
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-app.png"), fullPage: false });

  // Title block and Contents sidebar (restyle).
  const h1 = (await desktop.textContent("header.page-head h1")).trim();
  check("desktop: title block heading", h1 === "Counting Drops from an IV Drip", h1);
  const attrib = (await desktop.textContent("header.page-head .attribution")).trim();
  check("desktop: title block course line", attrib.includes("Undergraduate fluid mechanics course project, 2026"), attrib.slice(0, 80));
  check("desktop: title block names the group", ["Alyssa Cleland", "Layla Kerns", "Krya Cummings"].every((n) => attrib.includes(n)), attrib.slice(0, 140));
  const contentsOpen = await desktop.$eval("#site-contents", (el) => el.open);
  check("desktop: Contents block is open", contentsOpen);
  const contentsTabLinks = await desktop.$$eval("#site-contents > ul > li > a", (links) => links.map((a) => a.getAttribute("href")));
  check("desktop: Contents lists all 8 tabs", contentsTabLinks.length === 8, contentsTabLinks.join(","));
  for (const href of ["#theory-tate", "#app-flow", "#tests-manufacturer", "#python-step-3"]) {
    const present = (await desktop.$(`#site-contents a[href="${href}"]`)) !== null;
    check("desktop: Contents links " + href, present);
  }
  // A Contents link switches tab, sets the address fragment, and highlights.
  await desktop.click('#site-contents a[href="#theory-tate"]');
  await desktop.waitForFunction(() => window.location.hash === "#theory-tate", null, { timeout: 5000 });
  const theoryActive = await desktop.$eval("#tab-theory", (el) => el.classList.contains("active"));
  check("desktop: Contents link opens the Theory tab", theoryActive);
  check("desktop: Contents link sets the address fragment", (await desktop.evaluate(() => window.location.hash)) === "#theory-tate");
  await desktop.waitForFunction(() => {
    const a = document.querySelector('#site-contents a[href="#theory-tate"]');
    return a && a.classList.contains("active");
  }, null, { timeout: 10000 });
  check("desktop: Contents highlights the section in view", true);
  // A Contents tab link switches tabs.
  await desktop.click('#site-contents a[href="#tab-tests"]');
  await desktop.waitForTimeout(300);
  const testsActive = await desktop.$eval("#tab-tests", (el) => el.classList.contains("active"));
  check("desktop: Contents tab link opens the Tests tab", testsActive);
  await desktop.click('nav.tabs button[data-tab="tab-app"]');
  await desktop.waitForTimeout(300);
  await desktop.evaluate(() => { const s = document.querySelector("aside.sidebar"); s.scrollTop = s.scrollHeight; });
  await desktop.waitForTimeout(300);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-contents.png"), fullPage: false });
  await desktop.click('nav.tabs button[data-tab="tab-theory"]');
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-theory.png"), fullPage: false });
  await desktop.click('nav.tabs button[data-tab="tab-python"]');
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-python.png"), fullPage: false });
  await desktop.close();
  await desktopCtx.close();

  // --- Scriptable self-test mode ---
  const stCtx = await browser.newContext({ viewport: { width: 1280, height: 800 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(stCtx);
  const st = await stCtx.newPage();
  st.on("pageerror", (err) => consoleErrors.push("selftest pageerror: " + err.message));
  await st.goto(base + "?selftest", { waitUntil: "domcontentloaded" });
  await st.waitForSelector('body[data-selftest="pass"]', { timeout: 120000 });
  check("?selftest: body[data-selftest=pass]", true);
  await st.close();
  await stCtx.close();

  // --- Opening with a fragment displays that panel ---
  const fragCtx = await browser.newContext({ viewport: { width: 1280, height: 800 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(fragCtx);
  const frag = await fragCtx.newPage();
  await frag.goto(base + "#theory-poiseuille", { waitUntil: "domcontentloaded" });
  await frag.waitForSelector("#py-status.ready", { timeout: 120000 });
  const fragTheoryActive = await frag.$eval("#tab-theory", (el) => el.classList.contains("active"));
  check("fragment #theory-poiseuille: Theory tab displays", fragTheoryActive);
  check("fragment #theory-poiseuille: address kept", (await frag.evaluate(() => window.location.hash)) === "#theory-poiseuille");
  await frag.close();
  await fragCtx.close();

  // --- Mobile ---
  const mobileCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(mobileCtx);
  const mobile = await mobileCtx.newPage();
  const mobileErrors = [];
  mobile.on("console", (msg) => {
    if (msg.type() === "error") mobileErrors.push(msg.text());
  });
  mobile.on("pageerror", (err) => mobileErrors.push("pageerror: " + err.message));
  await mobile.goto(base, { waitUntil: "domcontentloaded" });
  await mobile.waitForSelector("#py-status.ready", { timeout: 120000 });
  const scrollWidth = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile 390px: no horizontal scroll", scrollWidth <= 391, "scrollWidth=" + scrollWidth);
  check("mobile: no console errors", mobileErrors.length === 0, mobileErrors.slice(0, 3).join(" | "));
  await mobile.waitForFunction(
    () => document.getElementById("selftest-output").textContent.includes("checks passed"),
    { timeout: 60000 }
  );
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-app.png"), fullPage: false });
  const mobileContentsOpen = await mobile.$eval("#site-contents", (el) => el.open);
  check("mobile: Contents block is collapsed", mobileContentsOpen === false);
  await mobile.click("#site-contents summary");
  await mobile.waitForTimeout(300);
  const mobileContentsOpened = await mobile.$eval("#site-contents", (el) => el.open);
  check("mobile: Contents block opens on tap", mobileContentsOpened);
  const mobileScrollOpen = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile: no horizontal scroll with Contents open", mobileScrollOpen <= 391, "scrollWidth=" + mobileScrollOpen);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-contents.png"), fullPage: false });
  await mobile.close();
  await mobileCtx.close();
} finally {
  if (browser) await browser.close();
  server.close();
}

console.log(failures.length === 0 ? "ALL PLAYWRIGHT CHECKS PASSED" : "FAILURES: " + failures.join(", "));
process.exit(failures.length === 0 ? 0 : 1);
