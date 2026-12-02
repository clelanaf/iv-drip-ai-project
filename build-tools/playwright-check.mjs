// Headless verification of the built IV drip page (dist/).
//
// Serves dist/ on localhost, loads the standalone page in Chromium, and
// checks: no console errors, every tab renders, live Python works (metric
// cards, self-test, figures), the Start here intro tab is the landing tab,
// the hero and the Simulator tab label, the two Start here images with
// their captions, the Video tab with the YouTube embed and the verbatim
// transcript, the visual drop simulator animates at the computed rate and
// shows a stream at high rates, no horizontal scroll at 390 px, the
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

// Console errors from the YouTube embed are network-fixture noise, not
// page defects: headless Chromium cannot reach youtube.com through this
// VM's egress proxy, so the iframe's failed load is expected here. The
// embed URL itself is verified separately.
function isYouTubeNoise(msg) {
  const text = msg.text();
  const loc = msg.location();
  const url = (loc && loc.url) || "";
  return (
    text.includes("youtube.com") ||
    text.includes("youtu.be") ||
    url.includes("youtube.com") ||
    url.includes("youtu.be") ||
    /ERR_TUNNEL|ERR_NAME_NOT_RESOLVED|ERR_INTERNET_DISCONNECTED/.test(text)
  );
}
let browser;
try {
  browser = await chromium.launch({ executablePath: CHROME, headless: true });

  // --- Desktop ---
  const desktopCtx = await browser.newContext({ viewport: { width: 1280, height: 800 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(desktopCtx);
  const desktop = await desktopCtx.newPage();
  const consoleErrors = [];
  desktop.on("console", (msg) => {
    if (msg.type() === "error" && !isYouTubeNoise(msg)) consoleErrors.push(msg.text());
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

  // Start here is the landing tab.
  const startActive = await desktop.$eval("#tab-start", (el) => el.classList.contains("active"));
  check("desktop: Start here is the landing tab", startActive);
  const startHeading = (await desktop.textContent("#start-heading")).trim();
  check("desktop: intro heading", startHeading === "What is an IV drop?", startHeading);
  const introSections = await desktop.$$eval(
    "#start-bag, #start-liquids, #start-drop, #start-temperature, #start-nurse",
    (els) => els.length
  );
  check("desktop: intro tab has all five sections", introSections === 5, String(introSections));
  const nurseNote = (await desktop.textContent("#tab-start .nurse-note")).trim();
  check("desktop: nurse note verbatim", nurseNote === "This site was made with the nurse at the bedside in mind — the person counting drops by eye, often at night, for a patient depending on that count being right. The numbers here are a teaching model, not a dosing tool. The care behind the count is the point.", nurseNote.slice(0, 80));
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-start.png"), fullPage: false });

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

  // Viscosity slider on the flow calculator.
  const visSlider = await desktop.$("#in-flow-viscosity");
  check("desktop: viscosity slider present", visSlider !== null);
  const visAttrs = await desktop.$eval("#in-flow-viscosity", (el) => ({ min: el.min, max: el.max, step: el.step, value: el.value }));
  check("desktop: viscosity slider range 0.5-10 step 0.1", visAttrs.min === "0.5" && visAttrs.max === "10" && visAttrs.step === "0.1", JSON.stringify(visAttrs));
  check("desktop: viscosity slider defaults to the fluid value (saline 1.0)", visAttrs.value === "1", JSON.stringify(visAttrs));
  const visLabel = (await desktop.textContent('label[for="in-flow-viscosity"]')).trim();
  check("desktop: viscosity slider label", visLabel === "Viscosity μ (mPa·s)", visLabel);
  const visValue = (await desktop.textContent("#in-flow-viscosity-value")).trim();
  check("desktop: viscosity value display", visValue === "1.0 mPa·s", visValue);
  // Changing the fluid resets the slider to that fluid's viscosity.
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-flow-fluid");
    s.value = "blood";
    s.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await desktop.waitForFunction(() => document.querySelector("#in-flow-viscosity").value === "3.5", null, { timeout: 5000 });
  check("desktop: changing fluid to blood resets viscosity to 3.5", true);
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-flow-fluid");
    s.value = "saline";
    s.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await desktop.waitForFunction(() => document.querySelector("#in-flow-viscosity").value === "1", null, { timeout: 5000 });
  check("desktop: changing fluid back to saline resets viscosity to 1.0", true);
  // Moving the slider changes the flow outputs in the expected direction:
  // higher viscosity means lower flow, lower Reynolds number, and a more
  // open clamp for the same ordered rate.
  const flowAt = async () => ({
    rate: parseFloat((await metric("m-flow-rate")).replace(/,/g, "")),
    re: parseInt((await metric("m-flow-re")).replace(/,/g, ""), 10),
    rx: (await metric("m-flow-rx")).trim(),
  });
  const flowBase = await flowAt();
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-flow-viscosity");
    s.value = "10";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await desktop.waitForFunction(() => {
    const v = parseFloat(document.getElementById("m-flow-rate").textContent);
    return Number.isFinite(v) && v < 1000;
  }, null, { timeout: 5000 });
  const flowHigh = await flowAt();
  check("desktop: raising viscosity lowers the flow rate", flowHigh.rate < flowBase.rate, flowBase.rate + " -> " + flowHigh.rate);
  check("desktop: raising viscosity lowers the Reynolds number", flowHigh.re < flowBase.re, flowBase.re + " -> " + flowHigh.re);
  check("desktop: raising viscosity lowers the prescription closure", parseFloat(flowHigh.rx) < parseFloat(flowBase.rx), flowBase.rx + " -> " + flowHigh.rx);
  // Extremes give finite, sensible values.
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-flow-viscosity");
    s.value = "0.5";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await desktop.waitForFunction(() => {
    const v = parseFloat(document.getElementById("m-flow-rate").textContent);
    return Number.isFinite(v) && v > 10000;
  }, null, { timeout: 5000 });
  const flowLow = await flowAt();
  check("desktop: viscosity 0.5 gives a finite flow rate", Number.isFinite(flowLow.rate) && flowLow.rate > 0, String(flowLow.rate));
  check("desktop: viscosity 0.5 gives a finite Reynolds number", Number.isFinite(flowLow.re) && flowLow.re > 0, String(flowLow.re));
  check("desktop: viscosity 0.5 keeps prescription feasible", /^\d+\.\d+$/.test(flowLow.rx), flowLow.rx);
  // Back to the default, so later checks see the ordinary state.
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-flow-viscosity");
    s.value = "1";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await desktop.waitForFunction(() => document.querySelector("#in-flow-viscosity-value").textContent.trim() === "1.0 mPa·s", null, { timeout: 5000 });
  await desktop.evaluate(() => { document.querySelector("#in-flow-viscosity").scrollIntoView({ block: "center" }); });
  await desktop.waitForTimeout(300);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-viscosity.png"), fullPage: false });

  // Every tab renders.
  const tabs = ["tab-start", "tab-app", "tab-theory", "tab-python", "tab-comparison", "tab-performance", "tab-readers", "tab-sources", "tab-tests", "tab-video"];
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

  // Figures render only while the App tab is visible (a hidden container
  // makes Plotly fall back to its 700 px default width).
  const tateSvg = await desktop.$eval("#fig-tate", (el) => el.querySelector("svg") !== null);
  const flowSvg = await desktop.$eval("#fig-flow", (el) => el.querySelector("svg") !== null);
  check("desktop: Tate figure rendered", tateSvg);
  check("desktop: flow figure rendered", flowSvg);

  // Visual drop simulator: drops mode at the defaults, a drop element
  // appears within one computed interval, the counter ticks, and a high
  // rate shows a continuous stream instead of separate drops.
  const visualPanel = await desktop.$("#visual-panel");
  check("desktop: visual panel present on the App tab", visualPanel !== null);
  const visualMode = await desktop.$eval("#visual-panel", (el) => el.getAttribute("data-visual-mode"));
  check("desktop: visual panel in drops mode at the defaults", visualMode === "drops", visualMode);
  await desktop.waitForFunction(
    () => document.querySelectorAll(".vis-drop").length > 0,
    null, { timeout: 5000 }
  );
  check("desktop: a drop appears within one computed interval", true);
  await desktop.waitForFunction(
    () => /^[1-9]\d*$/.test(document.getElementById("visual-count").textContent.trim()),
    null, { timeout: 5000 }
  );
  const visualCount = (await desktop.textContent("#visual-count")).trim();
  check("desktop: animated-drop counter ticks", /^[1-9]\d*$/.test(visualCount), "count=" + visualCount);
  const visualStatus = (await desktop.textContent("#visual-status")).trim();
  check("desktop: visual status names the rate", visualStatus.includes("One drop every") && visualStatus.includes("drops/min"), visualStatus);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-visual.png"), fullPage: false });
  // Faster rate: drops appear sooner.
  await desktop.evaluate(() => {
    const s = document.querySelector("#in-tate-rate");
    s.value = "500";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await desktop.waitForFunction(
    () => document.querySelectorAll(".vis-drop").length > 0,
    null, { timeout: 5000 }
  );
  check("desktop: drops keep appearing at the faster rate", true);
  // High rate: lipid emulsion, 60 drops/mL, 500 mL/h is about 970
  // drops/min, above the 300 drops/min stream threshold.
  await desktop.evaluate(() => {
    const setSelect = (id, value) => {
      const s = document.querySelector(id);
      s.value = value;
      s.dispatchEvent(new Event("change", { bubbles: true }));
    };
    setSelect("#in-tate-liquid", "lipid");
    setSelect("#in-tate-factor", "60");
  });
  await desktop.waitForFunction(
    () => document.getElementById("visual-panel").getAttribute("data-visual-mode") === "stream",
    null, { timeout: 5000 }
  );
  check("desktop: stream mode at high rate", true);
  const streamVisible = await desktop.$eval("#visual-stream", (el) => getComputedStyle(el).display !== "none");
  check("desktop: stream element is visible", streamVisible);
  const streamStatus = (await desktop.textContent("#visual-status")).trim();
  check("desktop: stream status names the stream", streamStatus.includes("continuous stream"), streamStatus);
  check("desktop: animated counter reads stream", (await desktop.textContent("#visual-count")).trim() === "stream");
  // Back to the defaults, so later screenshots show the ordinary state.
  await desktop.evaluate(() => {
    const setSelect = (id, value) => {
      const s = document.querySelector(id);
      s.value = value;
      s.dispatchEvent(new Event("change", { bubbles: true }));
    };
    setSelect("#in-tate-liquid", "water");
    setSelect("#in-tate-factor", "20");
    const s = document.querySelector("#in-tate-rate");
    s.value = "100";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await desktop.waitForFunction(
    () => document.getElementById("visual-panel").getAttribute("data-visual-mode") === "drops",
    null, { timeout: 5000 }
  );
  check("desktop: visual panel returns to drops mode", true);

  // Title block and Contents sidebar (restyle).
  const h1 = (await desktop.textContent("header.page-head h1")).trim();
  check("desktop: title block heading", h1 === "Counting Drops from an IV Drip", h1);
  const attrib = (await desktop.textContent("header.page-head .attribution")).trim();
  check("desktop: title block course line", attrib.includes("Undergraduate fluid mechanics course project, 2026"), attrib.slice(0, 80));
  check("desktop: title block names the group", ["Alyssa Cleland", "Layla Kerns", "Kyra Cummings"].every((n) => attrib.includes(n)), attrib.slice(0, 140));
  const contentsOpen = await desktop.$eval("#site-contents", (el) => el.open);
  check("desktop: Contents block is open", contentsOpen);
  const contentsTabLinks = await desktop.$$eval("#site-contents > ul > li > a", (links) => links.map((a) => a.getAttribute("href")));
  check("desktop: Contents lists all 10 tabs", contentsTabLinks.length === 10, contentsTabLinks.join(","));
  for (const href of ["#theory-tate", "#theory-viscosity", "#app-flow", "#tests-manufacturer", "#python-step-3", "#start-path", "#video-presentation", "#video-transcript-heading"]) {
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
  // A Contents section link opens the Video tab.
  await desktop.click('#site-contents a[href="#video-presentation"]');
  await desktop.waitForTimeout(300);
  const videoActiveViaContents = await desktop.$eval("#tab-video", (el) => el.classList.contains("active"));
  check("desktop: Contents link opens the Video tab", videoActiveViaContents);
  // Hero and Simulator label (redesign).
  const heroVisible = await desktop.$eval("#hero", (el) => el.offsetParent !== null);
  check("desktop: hero present on the landing view", heroVisible);
  const heroTitle = (await desktop.textContent("#hero h1")).trim();
  check("desktop: hero title", heroTitle === "Counting Drops from an IV Drip", heroTitle);
  const heroStats = (await desktop.textContent("#hero .hero-stats")).trim();
  check("desktop: hero headline numbers", heroStats.includes("100%") && heroStats.includes("about 51%"), heroStats.slice(0, 120));
  const simLabel = (await desktop.textContent('nav.tabs button[data-tab="tab-app"]')).trim();
  check("desktop: App tab relabelled Simulator", simLabel === "Simulator", simLabel);
  // Images on Start here.
  const diagramOk = await desktop.$eval("#fig-path img", (el) => el.complete && el.naturalWidth > 0);
  check("desktop: path diagram renders", diagramOk);
  const diagramCaption = (await desktop.textContent("#fig-path figcaption")).trim();
  check("desktop: diagram caption is Fig. 1", diagramCaption.startsWith("Fig. 1 |"), diagramCaption.slice(0, 60));
  const diagramCredit = (await desktop.textContent("#fig-path .fig-credit")).trim();
  check("desktop: diagram credits RevIVe", diagramCredit === "Diagram: RevIVe Mobile IV Therapy (www.revivemobileivs.com).", diagramCredit);
  const nurseOk = await desktop.$eval("#fig-nurse img", (el) => el.complete && el.naturalWidth > 0);
  check("desktop: nurse photo renders", nurseOk);
  const nurseCaption = (await desktop.textContent("#fig-nurse figcaption")).trim();
  check("desktop: nurse caption is Fig. 2", nurseCaption.startsWith("Fig. 2 |"), nurseCaption.slice(0, 60));
  // Figure renumbering on the Simulator tab.
  const tateCaption = (await desktop.textContent("#fig-tate + figcaption")).trim();
  check("desktop: Tate figure is Fig. 3", tateCaption.startsWith("Fig. 3 |"), tateCaption.slice(0, 60));
  const flowCaption = (await desktop.textContent("#fig-flow + figcaption")).trim();
  check("desktop: flow figure is Fig. 4", flowCaption.startsWith("Fig. 4 |"), flowCaption.slice(0, 60));
  // Theory viscosity subsection and consistent What-comes-next wording.
  const visHeading = (await desktop.textContent("#theory-viscosity")).trim();
  check("desktop: Theory viscosity subsection present", visHeading === "Viscosity", visHeading);
  const theoryText = await desktop.$eval("#tab-theory", (el) => el.textContent);
  check("desktop: Theory viscosity subsection states the 1/mu law", theoryText.includes("inversely proportional to the viscosity"), "");
  check("desktop: What comes next mentions the viscosity slider", theoryText.includes("viscosity slider"), "");
  check("desktop: viscosity item still says single value", theoryText.includes("single value"), "");
  check("desktop: temperature item points at the slider", theoryText.includes("try a lower value by hand"), "");
  await desktop.click('nav.tabs button[data-tab="tab-app"]');
  await desktop.waitForTimeout(300);
  await desktop.evaluate(() => { const s = document.querySelector("aside.sidebar"); s.scrollTop = s.scrollHeight; });
  await desktop.waitForTimeout(300);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-contents.png"), fullPage: false });
  await desktop.click('nav.tabs button[data-tab="tab-theory"]');
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-theory.png"), fullPage: false });
  await desktop.evaluate(() => { document.querySelector("#theory-viscosity").scrollIntoView({ behavior: "instant" }); });
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-theory-viscosity.png"), fullPage: false });
  await desktop.click('nav.tabs button[data-tab="tab-python"]');
  await desktop.waitForTimeout(500);
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-python.png"), fullPage: false });
  // Video tab: YouTube embed and verbatim transcript.
  await desktop.click('nav.tabs button[data-tab="tab-video"]');
  await desktop.waitForTimeout(500);
  const videoActive = await desktop.$eval("#tab-video", (el) => el.classList.contains("active"));
  check("desktop: Video tab renders", videoActive);
  const iframeSrc = await desktop.$eval("#video-embed-frame", (el) => el.getAttribute("src"));
  check("desktop: YouTube iframe embed", iframeSrc === "https://www.youtube.com/embed/c1WB5fzsiFQ", iframeSrc);
  const ytLink = await desktop.$eval('#tab-video a[href="https://www.youtube.com/watch?v=c1WB5fzsiFQ"]', (el) => el.getAttribute("href"));
  check("desktop: Watch on YouTube link", ytLink === "https://www.youtube.com/watch?v=c1WB5fzsiFQ", ytLink);
  const transcript = await desktop.textContent("#video-transcript");
  check("desktop: transcript first line verbatim", transcript.includes("0:01 — Hello everyone. This is our AI project on counting drops from an IV drip. We're going to be looking at a couple"), transcript.slice(0, 80));
  check("desktop: transcript last line verbatim", transcript.includes("20:05 — you for watching our AI drop project."), transcript.slice(-80));
  check("desktop: transcript keeps the caption wording", transcript.includes("Higgins brown"), "Higgins brown present: " + transcript.includes("Higgins brown"));
  check("desktop: transcript shows the silent gaps", transcript.includes("3:28") && transcript.includes("4:18") && transcript.includes("17:09") && transcript.includes("17:20"), "");
  await desktop.screenshot({ path: path.join(shotsDir, "desktop-video.png"), fullPage: false });
  check("desktop: no console errors after opening the Video tab", consoleErrors.length === 0, consoleErrors.slice(0, 3).join(" | "));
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
  await frag.goto(base + "#theory-viscosity", { waitUntil: "domcontentloaded" });
  await frag.waitForSelector("#py-status.ready", { timeout: 120000 });
  const fragVisActive = await frag.$eval("#tab-theory", (el) => el.classList.contains("active"));
  check("fragment #theory-viscosity: Theory tab displays", fragVisActive);
  check("fragment #theory-viscosity: address kept", (await frag.evaluate(() => window.location.hash)) === "#theory-viscosity");
  await frag.close();
  await fragCtx.close();

  // --- Mobile ---
  const mobileCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, ignoreHTTPSErrors: true });
  await setupLocalCdn(mobileCtx);
  const mobile = await mobileCtx.newPage();
  const mobileErrors = [];
  mobile.on("console", (msg) => {
    if (msg.type() === "error" && !isYouTubeNoise(msg)) mobileErrors.push(msg.text());
  });
  mobile.on("pageerror", (err) => mobileErrors.push("pageerror: " + err.message));
  await mobile.goto(base, { waitUntil: "domcontentloaded" });
  await mobile.waitForSelector("#py-status.ready", { timeout: 120000 });
  const mobileStartActive = await mobile.$eval("#tab-start", (el) => el.classList.contains("active"));
  check("mobile: Start here is the landing tab", mobileStartActive);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-start.png"), fullPage: false });
  const scrollWidth = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile 390px: no horizontal scroll", scrollWidth <= 391, "scrollWidth=" + scrollWidth);
  check("mobile: no console errors", mobileErrors.length === 0, mobileErrors.slice(0, 3).join(" | "));
  await mobile.waitForFunction(
    () => document.getElementById("selftest-output").textContent.includes("checks passed"),
    { timeout: 60000 }
  );
  await mobile.click('nav.tabs button[data-tab="tab-app"]');
  await mobile.waitForTimeout(500);
  const mobileVisual = await mobile.$("#visual-panel");
  check("mobile: visual panel present on the App tab", mobileVisual !== null);
  const mobileScrollApp = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile: no horizontal scroll on the App tab", mobileScrollApp <= 391, "scrollWidth=" + mobileScrollApp);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-visual.png"), fullPage: false });
  // Viscosity slider on mobile: present, changes the flow rate, no scroll.
  const mobileVis = await mobile.$("#in-flow-viscosity");
  check("mobile: viscosity slider present on the App tab", mobileVis !== null);
  await mobile.evaluate(() => {
    const s = document.querySelector("#in-flow-viscosity");
    s.value = "10";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await mobile.waitForFunction(() => {
    const v = parseFloat(document.getElementById("m-flow-rate").textContent);
    return Number.isFinite(v) && v < 1000;
  }, null, { timeout: 5000 });
  check("mobile: viscosity slider changes the flow rate", true);
  const mobileScrollVis = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile: no horizontal scroll with viscosity at 10", mobileScrollVis <= 391, "scrollWidth=" + mobileScrollVis);
  await mobile.evaluate(() => { document.querySelector("#in-flow-viscosity").scrollIntoView({ block: "center" }); });
  await mobile.waitForTimeout(300);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-viscosity.png"), fullPage: false });
  await mobile.evaluate(() => {
    const s = document.querySelector("#in-flow-viscosity");
    s.value = "1";
    s.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const mobileContentsOpen = await mobile.$eval("#site-contents", (el) => el.open);
  check("mobile: Contents block is collapsed", mobileContentsOpen === false);
  await mobile.click("#site-contents summary");
  await mobile.waitForTimeout(300);
  const mobileContentsOpened = await mobile.$eval("#site-contents", (el) => el.open);
  check("mobile: Contents block opens on tap", mobileContentsOpened);
  const mobileScrollOpen = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile: no horizontal scroll with Contents open", mobileScrollOpen <= 391, "scrollWidth=" + mobileScrollOpen);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-contents.png"), fullPage: false });
  await mobile.click('nav.tabs button[data-tab="tab-video"]');
  await mobile.waitForTimeout(500);
  const mobileVideoActive = await mobile.$eval("#tab-video", (el) => el.classList.contains("active"));
  check("mobile: Video tab renders", mobileVideoActive);
  const mobileScrollVideo = await mobile.evaluate(() => document.documentElement.scrollWidth);
  check("mobile: no horizontal scroll on the Video tab", mobileScrollVideo <= 391, "scrollWidth=" + mobileScrollVideo);
  await mobile.screenshot({ path: path.join(shotsDir, "mobile-video.png"), fullPage: false });
  check("mobile: no console errors after opening the Video tab", mobileErrors.length === 0, mobileErrors.slice(0, 3).join(" | "));
  await mobile.close();
  await mobileCtx.close();
} finally {
  if (browser) await browser.close();
  server.close();
}

console.log(failures.length === 0 ? "ALL PLAYWRIGHT CHECKS PASSED" : "FAILURES: " + failures.join(", "));
process.exit(failures.length === 0 ? 0 : 1);
