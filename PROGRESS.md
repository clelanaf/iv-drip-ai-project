# IV Drip AI Project — Progress Record

Status: **VISCOSITY SLIDER AND THEORY SECTION BUILT AND VERIFIED, NOT YET PUBLISHED** 2026-12-02 ~14:45 EST. Build clean (pytest 691 passed, selftest 24/24, Playwright 111/111); standalone 5,073,965 bytes. Push needs the user's approval. Previous state: professional redesign (exhibit style) with Video tab published and verified 2026-12-02 ~09:25 EST (main 319e481d, gh-pages standalone 28ecccba + supporting files 3f2f13f3); served bytes cmp-verified (standalone 5,044,307 bytes). Live at https://clelanaf.github.io/iv-drip-ai-project/iv-drip/ (still serving the pre-viscosity page until this update is pushed). Known blocker (unchanged): the deck `.pptx` is binary and neither `push_files` nor `create_or_update_file` accepts binary content (both are UTF-8 only), so the deck file cannot be pushed with the GitHub connector; the page links it at `docs/IV_Drip_Drop_Counting_AI_Project.pptx` and that link will 404 until the file is uploaded another way (e.g. github.com web upload to the `gh-pages` branch). The same UTF-8-only limit applies to the binary build inputs on `main` (the two `.woff2` fonts, the two image files); a fresh clone of `main` cannot rebuild until those are uploaded another way.

## Viscosity slider and Theory section (2026-12-02, built, not yet published)

- **Slider.** Flow-calculator controls gain `in-flow-viscosity`: a range input, 0.5–10 mPa·s in steps of 0.1, with a live value display, placed after the fluid select in the same style as the other sliders. Default is the selected fluid's viscosity (saline 1.0, blood 3.5 mPa·s); changing the fluid select resets the slider to that fluid's value, read from the reference implementation (`fluid_viscosity_mpa_s`) so the page carries no second copy of the values. The value is the μ used by the flow model for that reading; density still comes from the selected fluid.
- **Python reference.** `flow_rate_m3_per_s`, `flow_rate_ml_per_h`, `reynolds_number`, and `prescription_closure` take an optional `viscosity_mpa_s=None` (None = the fluid's tabulated value); a non-positive override raises ValueError. New helper `fluid_viscosity_mpa_s(fluid)`. All 188 existing tests pass unchanged. New tests (503): a sweep of μ in {0.5, 1.0, 3.5, 10} mPa·s across gauges 14G–24G, heights 0.1–2.0 m, closures 0–0.99 (480 cases, all finite and non-negative, prescription feasible); Q ∝ 1/μ at fixed geometry and driving pressure (ratio exactly 2.0 on doubling μ); Re ∝ 1/μ² (ratio exactly 4.0 on doubling μ); prescription closure falls as μ rises (0.9525 at 0.5, 0.9434 at 1.0, 0.9217 at 3.5, 0.8951 at 10.0 mPa·s for 20G, h = 0.8 m, 100 mL/h) while still hitting the ordered rate exactly. **Correction to the brief:** the brief expected the prescription closure to rise with μ; the module and the resistance algebra show the opposite — higher viscosity raises the fixed-segment resistance, so less clamp resistance is needed for the same target and the clamp ends up more open. The test asserts the true direction (saline 0.9434, blood 0.9231 at the same settings).
- **Page wiring.** `computeAll` passes the slider value into `app_flow`; the flow metric cards (flow rate, Reynolds number, prescription closure) and the flow figure update live from it; the "For Python readers" steps show `viscosity_mpa_s=` in the flow, Reynolds, and prescription calls. No JavaScript model arithmetic beyond passing the value.
- **Theory.** New headed subsection `theory-viscosity` ("Viscosity") between the Poiseuille section and the Reynolds section (Contents/TOC entry and `#theory-viscosity` fragment work). Journal-formal register, μ defined at first use in pascal-seconds (mPa·s shown): what viscosity measures; the values used (saline 1.0, blood 3.5 mPa·s approximate); the law \(Q = \Delta P / (\mu S)\) with the geometric factor \(S = \sum 8L/(\pi r^4)\) in m⁻³; \(Q \propto 1/\mu\) and \(Re \propto 1/\mu^2\); worked example computed by running the module (20G, saline, h = 0.8 m, wide open: μ = 1.0 → 6082 mL/h, Re = 2689 turbulent; μ = 2.0 → 3041 mL/h, Re = 672 laminar); prescription closure falling with μ (0.94 at 1.0, 0.92 at 3.5 mPa·s for 20G, h = 0.8 m, 100 mL/h); the slider range and reset behaviour; the blood shear-thinning caveat (a single μ is approximate, the slider does not model μ varying with shear rate). No new citations (12 still resolve); no new factual values beyond the already-published 1.0/3.5 and the computed example. The two now-stale "What comes next" sentences were updated: the intro now says one surface tension and one density per liquid with a single viscosity value varied by the slider, the "Viscosity and flow-rate effects" item now says the slider varies μ as a single value and still misses shear-thinning, and the "Temperature-dependent viscosity" item now points at the slider for trying a lower value by hand (temperature still does not change μ automatically). The Simulator assumptions bullet now says the slider defaults to 3.5 mPa·s for blood. The Tests-tab sweep text now includes viscosity 0.5–10 mPa·s.
- **Notebook.** Viscosity slider added to the flow widgets cell (0.5–10 mPa·s, step 0.1, default 1.0, labelled with the fluid values), passed as `viscosity_mpa_s` to the flow calls, and shown in the flow display ("Viscosity μ = … mPa·s (slider; saline 1.0, blood 3.5)"). The flow markdown notes the slider range and the shear-thinning caveat. Self-contained variant regenerated by build.py (AST-verified, 35 public names); marimo battery passes.
- **Bug found and fixed during verification (pre-existing, not caused by this change):** the sticky per-tab Contents block (`details.toc`, `position: sticky`) had no z-index, so KaTeX-rendered math later in a tab painted over it when the tab was scrolled — visible in the first `desktop-theory-viscosity.png` screenshot (the Q = ΔP/(μS) equation and the worked-example numbers showed through the Contents box). Fixed with `z-index: 2` on the sticky rule; the Contents box is now clean when scrolled, and the unscrolled layout is unchanged.
- **Verification, all pass:** build.py clean (pytest **691 passed** — 188 existing + 503 new; wrapper outputs match direct reference calls, including the override path; KaTeX rendered, 12 citations resolve; notebook variant AST-verified, 35 public names; marimo battery passes); **self-test 24 of 24** in Python and in the browser (`?selftest`); **Playwright 111 checks, all pass** (87 previous + 24 new: slider present with min 0.5 / max 10 / step 0.1 and the fluid's default, fluid change resets the slider both ways, raising viscosity lowers flow rate 6082.4 → 608.2 mL/h, Reynolds number 2689 → 27, and prescription closure 0.94 → 0.90, extremes 0.5 and 10 finite and sensible, Theory viscosity subsection present with its fragment id and Contents entry, "What comes next" wording consistent with the slider, fragment `#theory-viscosity` displays the Theory tab and keeps the address, no horizontal scroll at 390 px on the App tab with viscosity at 10, no console errors desktop and mobile). Screenshots inspected at desktop and mobile widths (Simulator with the new slider, Theory viscosity subsection after the z-index fix, mobile Simulator with the slider at 10.0 mPa·s): margins, overlaps, spacing, and alignment clean.
- Standalone page grew from 5,044,307 to **5,073,965 bytes** (+29,658 bytes; about 1 MB below the 6,073,109-byte size that failed the gh-pages push with HTTP 413). Nothing pushed; push needs the user's approval.

## Professional redesign (exhibit style) with Video tab (2026-12-02, built, not yet published)

## Professional redesign (exhibit style) with Video tab (2026-12-02, built, not yet published)

- **Hero** at the top of the landing view (dark muted green band, `#24402b`, in the page header): eyebrow "An interactive science exhibit", the title, the one-line question, the two headline numbers as stat cards (water 100% delivered, lipid emulsion 20% about 51% delivered, both at 20 °C, 20 drops/mL, 100 mL/h, counting the printed number), and an "Open the simulator" call to action that switches to the Simulator tab. The numbers are the model values (100.0% and 51.1%), written rounded.
- **Typography**: Space Grotesk headings, Inter body, matching the presentation deck. Both fonts are embedded as base64 data URIs in the standalone page (`web/assets/inter.woff2`, 48,256 bytes; `web/assets/space-grotesk.woff2`, 22,288 bytes; latin subsets from Google Fonts), so the page needs no font download at runtime. No new runtime dependency.
- **Theme refined, palette kept** (warm beige page, soft sage sidebar, cream cards, deep muted green headings): stronger type scale (body 17 px, h1 2.5 rem, h2 1.6 rem), more whitespace (main padding 32 px, content max-width 1060 px), cards with a soft shadow and a small hover lift, tab fade (0.25 s, disabled under `prefers-reduced-motion`), smooth scrolling. No new JavaScript animation library.
- **Simulator as centerpiece**: the "App" tab is relabelled "Simulator" (tab id `tab-app` and fragment unchanged; the Start here intro link text updated to match). Metric cards enlarged (value 1.9 rem, padding 18–20 px), the falling-drop visual enlarged (SVG 320×400 → 420×525 user units), and the hero call to action leads straight into it.
- **Images** (originals in `web/images/`, embedded as base64 data URIs in the standalone page so the downloaded file still shows them): the "Path of IV fluids" diagram (`diagram.png`, 1536×1154) in a new "The path of IV fluid" section (`start-path`) on Start here, captioned "Fig. 1 | Fluid flows from the sterile bag through the drip chamber and the roller clamp to the IV catheter and into the bloodstream." with the credit "Diagram: RevIVe Mobile IV Therapy (www.revivemobileivs.com)."; the nurse photo (`nurse.png`, 409×273) beside the nurse note (`fig-nurse`), captioned "Fig. 2 | A nurse adjusting an IV drip at the bedside." Figures renumbered in reading order: the Tate plot is now Fig. 3 and the flow plot Fig. 4 (captions only; no other content changed).
- **Video tab** (tenth tab, `tab-video`, last in order): "Presentation video" section with the YouTube embed `https://www.youtube.com/embed/c1WB5fzsiFQ` ("AI project video" by Alyssa Cleland, 20 minutes 11 seconds, unlisted; `loading="lazy"`), a "Watch on YouTube" link to `https://www.youtube.com/watch?v=c1WB5fzsiFQ`, and a "Verbatim YouTube auto-generated transcript" section in a scrollable block. The transcript is copied exactly from `video-transcript-youtube.txt` (fetched 2026-12-01 23:43 EST from YouTube's transcript panel; first line "0:01 — Hello everyone. ...", last line "20:05 — you for watching our AI drop project."; the silent gaps 3:28–4:18 and 17:09–17:20 are preserved; caption errors such as "Higgins brown" are kept, not corrected). `build.py` substitutes it from the file at build time and fails loudly if the file is missing; the header lines of the source file are dropped, only the timestamped caption lines are used.
- `build.py` also substitutes the fonts and images at build time (base64), with loud failures if any source file is missing. `python/iv_drip.py` and `notebook/iv-drip.py` untouched; no model, number, equation, citation, or content changes (12 citations still resolve; 14 display equations rendered — the template holds 14 `\[...\]` blocks, the "13" recorded earlier missed the link-section equation).
- **Verification, all pass**: build.py clean (pytest **188 passed**; wrapper outputs match; KaTeX rendered; embedded Python parsed; notebook variant AST-verified, 34 public names; marimo battery passes); **self-test 24 of 24** in Python and in the browser (`?selftest` sets `data-selftest="pass"`); **Playwright 87 checks, all pass** (60 previous + 27 new: hero present with title and headline numbers, Simulator label, diagram and nurse photo render with Fig. 1/Fig. 2 captions and the RevIVe credit, Tate/Flow figures renumbered Fig. 3/Fig. 4, Video tab renders with the c1WB5fzsiFQ embed and the Watch on YouTube link, transcript first and last lines verbatim with the caption wording and the silent gaps, Contents lists all 10 tabs with links to `#start-path`, `#video-presentation`, `#video-transcript-heading`, Contents links open the Video tab, no horizontal scroll at 390 px on Start here / Simulator / Video / Contents open, no console errors on desktop and mobile). One bug found and fixed during verification: the diagram's `max-width: 760px` overrode the `max-width: 100%` rule at the same specificity, so the 1536 px-wide image rendered at 760 px on a 390 px phone (scrollWidth 776); the rule is now `width: 100%; max-width: 760px`.
- **Notes for the record**: the YouTube iframe cannot load in the headless check (headless Chromium cannot reach youtube.com through the VM egress proxy), so the embed shows its dark placeholder in screenshots and the check filters console messages from the YouTube iframe load (the embed URL itself is verified, and oEmbed confirmed the video is embeddable); the live player loads normally in a real browser. Screenshots inspected at desktop and mobile widths (hero, Start here with both images, Simulator with enlarged cards and visual, Video tab with transcript, Theory with equations, mobile Start here and Video): margins, overlaps, spacing, and alignment clean. One pre-existing cosmetic note, unchanged: the "Animated in the last 15 s" text wraps in the narrow "Drops in 15 s" metric card. The deck's slide-3 screenshot still shows the pre-redesign site; re-shooting it is a separate deck step, not part of this build.
- Standalone page grew from 4,762,128 to **5,044,307 bytes** (fonts ~94 KB base64, images ~72 KB base64 as WebP, transcript ~15 KB, template changes). The first build embedded the PNGs (6,073,109 bytes) and the gh-pages push failed twice with HTTP 413 (request body too large), including for the standalone file alone, so the images were converted to WebP at display width (diagram 1000 px, quality 85, 45,162 bytes; nurse 409 px, quality 85, 9,194 bytes; PNG originals kept in `web/images/` for the record) and `build.py` now embeds `data:image/webp;base64`. The diagram text was checked on a rendered screenshot and stays crisp. Re-verified after the change: pytest 188 passed, build clean, Playwright all checks pass. Source pushed to main (3ca435d8, then 319e481d with the WebP change) after the user's approval; the dist push was split (standalone alone 28ecccba, then the remaining five files 3f2f13f3) to stay under the request-size limit. Published and verified 2026-12-02 ~09:25 EST: served bytes cmp-match (standalone 5,044,307 bytes, /iv-drip/ index matches).

## What comes next section and attribution correction (2026-12-01)

- "What comes next" section added to the Theory tab (`theory-next`), at the user's "sure you can add the whats next": the deck's three what's-next items (viscosity and flow-rate effects, the Bond number with equation \(\mathrm{Bo} = \rho g r^2 / \gamma\), infusion pump design) plus dripping versus jetting, temperature-dependent viscosity, minor losses, the draining bag, and the full Bernoulli equation. No new citations (12 still resolve), no model changes. Build clean (pytest 188 passed, KaTeX rendered). Playwright 60/60 pass after the cleared /tmp CDN mirror was rebuilt (the two timeouts were the missing mirror, not the page); the new section appears in the Theory Contents.
- Attribution correction, user 2026-12-01: the group member's name is spelled "Kyra Cummings", not "Krya Cummings", and there is no fourth member — the group is just the three of them (Alyssa Cleland, Layla Kerns, Kyra Cummings). Site title-block attribution changed from "Group of four: ... and a fourth member." to "Group of three: Alyssa Cleland, Layla Kerns, Kyra Cummings." The Playwright title-block check was updated to the corrected spelling. Deck v5 (IV_Drip_Drop_Counting_AI_Project_filled_v5.pptx, 11 slides) corrects the spelling on slides 1 and 11 and removes the "[Your name]" slot from the Contributions line on slide 11; renders of slides 1 and 11 verified clean. The video script's fourth-member stage directions are being reassigned to the three speakers (subagent, pending). People and group memory files updated (kyra-cummings.md renamed, group of three).
- Not yet pushed; push needs the user's approval.

## Visual simulator, intro tab, retheme (2026-12-01)

- New **"Start here"** tab, first in the tab order and the landing tab on load (9 tabs total). Page heading "What is an IV drop?", with a per-tab Contents block and fragment ids `start-heading`, `start-bag`, `start-liquids`, `start-drop`, `start-temperature`, `start-nurse`. Plain formal prose for a reader who has never seen an IV drop, every term defined at first use: what an IV bag is (sterile bag hung above the patient, gravity through tubing into a vein via a catheter, roller clamp, drip chamber); what goes into it (the seven liquids, one line each); what a drop is (fluid gathers at the tip until its weight overcomes surface tension; the printed drop factor is drops per millilitre measured with water); temperature (warmer liquid, lower surface tension, smaller drops, counting delivers less; colder, bigger drops, counting over-delivers), with the water example at 100 mL/h and 20 drops/mL verified by running `python/iv_drip.py`: **104% delivered at 0 °C (104.3% computed), 100% at 20 °C (100.0%), 96% at 40 °C (96.2%)**; the nurse note verbatim as approved. No new model on this tab; Tate's law and the temperature model are linked to the Theory tab (`data-tab-link` anchors that switch tabs, same behaviour as the Contents links) instead of duplicating equations.
- **Visual simulator** on the App tab, directly below the drop-size metric cards ("Watch the drops", `app-visual`): an inline SVG drawing of the IV bag, tubing, and drip chamber with labels. Drops fall from the chamber tip at the exact rate Python computes (interval 60 / drops-per-minute seconds, from the `drops_per_min` value already computed in `computeAll()`); each drop falls 70 px in 0.7 s with an ease-in and fades into the chamber fluid. Above 300 drops/min the drawing shows a continuous stream element instead of separate drops, with a status line naming the stream. A live counter of drops animated in the last 15 s sits in the "Drops in 15 s" metric card next to the computed value. Display only: no model arithmetic in JavaScript beyond the interval derived from the Python value. Before Python is ready the drawing is static with "Waiting for Python to load."; the animation pauses when the App tab is not active and resumes on return (timer restarts from `showTab`). Stream-mode threshold and the 300 drops/min wording match the existing warning text.
- **Retheme** to calm greens and beiges, muted tones: warm beige page `#f6f1e7`, soft sage sidebar `#dde6d5`, cream metric cards `#fffdf6`, deep muted green headings `#2f5233`, dark slate body text `#26302b`, muted green accents `#4a7a57` / links `#3f6b4a`, slider accent `#4a7a57`. The two Plotly figures use a muted green scale (seven steps `#24402b` to `#b7d3bc`, distinct dash patterns and marker symbols per series, so colour is never the only encoding) and muted tones for the flow figure (green bars, dark-green x markers for MedSource Labs, muted taupe open circles for FDA). Plot backgrounds are cream `#fffdf6` on the beige page. No model, content, or tab changes beyond this scope; `python/iv_drip.py` untouched.
- Bug found and fixed during verification: `renderFigures()` ran from `computeAll()` while the App tab was hidden (the landing tab is now Start here), so Plotly measured a zero-width container and fell back to its 700 px default, overflowing a 390 px phone (scrollWidth 716). `renderFigures()` now returns early unless the App tab is active; the figure data is kept and rendered when the tab opens, and the Playwright figure checks moved to after the App tab is shown.
- Verification battery, all pass: build.py clean (pytest **188 passed**; wrapper outputs match direct reference calls; KaTeX rendered, 12 citations resolve; notebook variant AST-verified, 34 public names; marimo battery passes); **self-test 24 of 24** in Python and in the browser (`?selftest` sets `data-selftest="pass"`); **Playwright 60 checks, all pass** (40 previous + 20 new: Start here is the landing tab on desktop and mobile, intro heading and all five sections, nurse note verbatim, Contents lists all 9 tabs, visual panel present, drops mode at the defaults, a drop element appears within one computed interval, the animated counter ticks, the visual status names the rate, drops keep appearing at the faster rate, stream mode at lipid 60 gtt/mL 500 mL/h (972.1 drops/min), stream element visible, stream status and counter read "stream", return to drops mode, no horizontal scroll on the App tab at 390 px). Screenshots inspected at desktop and mobile widths (Start here, App with visual panel, visual panel close-up, both figures, Theory, Python, mobile Start here and App): margins, overlaps, spacing, and alignment clean; the drop is visible mid-fall in the chamber; the lightest green series in Fig. 1 remains readable against the cream plot background.
- `/tmp/cdn-mirror` had been cleared again, so it was rebuilt with curl before the Playwright run (66 files, 15 MB: KaTeX 0.16.11 CSS + fonts, Pyodide 0.26.4 full).

## Visual simulator, intro tab, and retheme (2026-12-01)

- User approved 2026-12-01 11:12 EST (intro as its own tab): a visual simulator on the website, an intro tab explaining what an IV bag is / what goes into it / a nurse empathy message / temperature for someone who has never seen an IV drop, and a calm greens and beiges muted theme.
- "Start here" tab, first in the tab order and the landing tab on load (9 tabs total). Heading "What is an IV drop?", Contents block, fragment ids `start-heading`, `start-bag`, `start-liquids`, `start-drop`, `start-temperature`, `start-nurse`. Nurse note verbatim as approved. Temperature numbers computed from the module (water, 20 gtt/mL, 100 mL/h): 104.3% delivered at 0 °C, 100.0% at 20 °C, 96.2% at 40 °C, written rounded as 104% / 100% / 96%.
- Visual simulator on the App tab ("Watch the drops", below the drop-size metric cards): inline SVG of bag, tubing, and drip chamber; drops fall at 60 / drops-per-minute seconds from the Python-computed `drops_per_min`; stream mode above 300 drops/min; live counter of drops animated in the last 15 s in the "Drops in 15 s" card. Display only; static drawing with "Waiting for Python to load." before Python is ready; pauses when the App tab is not active.
- Retheme: warm beige `#f6f1e7`, soft sage sidebar `#dde6d5`, cream cards `#fffdf6`, deep muted green headings `#2f5233`, dark slate text `#26302b`. Both Plotly figures recolored to muted greens (Fig. 1 seven-step muted green scale with distinct dash patterns and marker symbols; Fig. 2 green bars, dark-green × MedSource markers, muted taupe open-circle FDA markers). No model, content, or tab changes beyond this scope; `python/iv_drip.py` untouched.
- Verification: pytest 188 passed; selftest 24/24 (Python and browser); Playwright 60/60 checks pass (40 previous + 20 new), re-run independently by the parent agent; screenshots inspected at desktop and mobile widths. Bug found and fixed during verification: `renderFigures()` ran from `computeAll()` while the App tab was hidden (landing tab now Start here), so Plotly measured a zero-width container and fell back to 700 px, overflowing a 390 px phone (scrollWidth 716); `renderFigures()` now returns early unless the App tab is active, and figure data is rendered when the tab opens.
- Published 2026-12-01 ~11:28 EST after the user's approval: source to main (1be2d85d), built files to gh-pages (4b6bf354); served bytes cmp-verified (standalone 4,751,101 bytes, root index, /iv-drip/ all match; first fetch served the cached pre-update page, match landed on the second check ~45 s later).

## Restyle (2026-11-30)

- The user asked for the site to take inspiration from a journal-paper-style example (Lucas–Washburn electrolyte-wetting paper site: Paper / Interactive demonstration / Supplementary material tabs, Contents sidebar) but explicitly not a carbon copy; the first plan was too close to the example and the user said so. Approved version, as built: the demo stays the homepage (page opens on the App tab); all 8 existing tabs and their content are unchanged; only two things are borrowed from the example — a Contents list down the side and a short title block at the top. No theme switch, no journal-paper sections, no video transcript or research paper sections.
- Title block: the page head now reads "Counting Drops from an IV Drip", the same one-line description as before, and an attribution line that now begins "Undergraduate fluid mechanics course project, 2026. Group of four: Alyssa Cleland, Layla Kerns, Krya Cummings, and a fourth member." No name was invented for the fourth member.
- Contents sidebar (`details#site-contents` at the foot of the input sidebar, built by `buildSiteContents()` in the page script): one entry per tab plus every headed section of that panel, with address-fragment links. It is open on desktop (viewport 701 px and wider) and collapsed as a Contents block on phones, following the same media-query rule as the per-tab contents. The section in view is highlighted via the same IntersectionObserver as the per-tab contents. A panel's own title heading is not listed twice: where a panel's first heading repeats the tab name, only the tab entry appears. The eight Python step headings gained fragment ids (`python-step-1` … `python-step-8`) so they appear in the Contents; every other headed section already had an id.
- Two navigation behaviours were fixed as part of the restyle (both pre-date it): (1) `openFromHash()` now restores the section fragment after `showTab()`, because `showTab()` replaces the address with the tab id — previously opening with `#theory-poiseuille` rewrote the address to `#tab-theory`, so the view was not shareable by copying the address. (2) The scroll-spy observer's top root margin changed from `-20%` to `0px`, so a section navigated to by fragment (heading at the top of the viewport, under the sticky tab bar) is highlighted immediately instead of only while scrolling.
- `build.py` now generates `dist/iv-drip/index.html` (`write_iv_drip_index()`, with a loud-failure check that the redirect target is present); the generated file is byte-identical to the manual file it replaces (verified by `cmp` against a copy taken before the rebuild), so a rebuild no longer drops the redirect. `dist/index.html` (root redirect) is still generated as before. No model changes: `python/iv_drip.py`, property data, validation tables, citations, and every number are untouched; the standalone page grew by 2,170 bytes (Contents block, title-block text, step ids, script).
- Build incident, fixed: the first restyle edit to `build.py` clobbered the `def write_root_index(output_dir):` line, so the build failed with `NameError: name 'write_root_index' is not defined` after writing the standalone page and notebook. The definition line was restored and the build then ran clean end to end.
- Verification battery, all pass: pytest 188 passed; wrapper outputs match direct reference calls; KaTeX rendered (13 display equations), placeholders filled, embedded Python parsed, 12 citations resolve; notebook variant generated (module inlined, AST-verified, 34 public names returned); marimo battery on the variant passes; deck copied to `dist/docs/`; `dist/iv-drip/index.html` byte-identical to the pre-restyle file by `cmp`.
- Playwright headless verification (`build-tools/playwright-check.mjs`, **40 checks, all pass** — the 23 original checks plus 17 new ones for the title block and Contents): Python ready; live self-test 24 of 24; no console errors (desktop and mobile); metric cards live (water, 20 gtt/mL, 100 mL/h: tip radius 1.586 mm, drop volume 0.0500 mL, 20.0 drops/mL, 33.3 drops/min, 100% delivered); flow panel live (20G, h = 0.8 m, wide open: 6082.4 mL/h, Re 2689); comparison, deck, and manufacturer tables 7/7/6 rows; both Plotly figures rendered; all 8 tabs render; `?selftest` sets `data-selftest="pass"`; mobile 390 px has no horizontal scroll (scrollWidth 390, also with Contents open); title block heading, course line, and group names present; Contents open on desktop listing all 8 tabs with section links (`#theory-tate`, `#app-flow`, `#tests-manufacturer`, `#python-step-3` checked); a Contents link opens the Theory tab, sets the address fragment to `#theory-tate`, and highlights the section in view; a Contents tab link opens the Tests tab; opening with `#theory-poiseuille` displays the Theory tab and keeps the address fragment; Contents collapsed on mobile, opens on tap, no horizontal scroll when open.
- Screenshots inspected at desktop and mobile widths (App, Contents, Theory, Python, mobile App, mobile Contents open): no overlaps, margins and spacing clean. The Contents list reads without duplicated tab names after the panel-title de-duplication fix above.
- Environment note: `/tmp/cdn-mirror` had been cleared since the first build, so the local CDN mirror was rebuilt before the Playwright run (KaTeX 0.16.11 CSS + 60 fonts, Pyodide 0.26.4 full: pyodide.js, pyodide.asm.js, pyodide.asm.wasm, python_stdlib.zip, pyodide-lock.json, all downloaded with curl). The check serves those assets from the local mirror via route interception; only the asset origin is stubbed.
- Deviations decided (to report, not in the artefact): none new. The restyle keeps the existing deviations (Pyodide on the main thread; KaTeX pre-rendered at build time).

## Build complete (2026-11-30)

- `build.py` runs clean: pytest 188 passed; wrapper outputs match direct
  reference calls; KaTeX rendered (13 display equations), placeholders
  filled, embedded Python parsed, 12 citations resolve; notebook variant
  generated (module inlined, AST-verified, 34 public names returned);
  marimo battery on the variant passes (check --strict, export script,
  pre-run HTML export); deck copied to `dist/docs/`; `dist/` contains
  `index.html`, `.nojekyll`, `iv-drip/iv-drip-standalone.html` (4,737,648
  bytes), `iv-drip/iv-drip.py`, `iv-drip/iv-drip-notebook.html`.
- Two build failures fixed during the session: (1) KaTeX 0.16.11 rejects
  `\,` immediately before a superscript group (`20\,^{\circ}` fails with
  "Got group of unknown type: 'internal'"; `20^{\circ}` and
  `20\ ^{\circ}` render fine) — the three `\,^{\circ}` occurrences in
  `web/template.html` were changed to `^{\circ}`. (2) The notebook-variant
  AST check failed because inlining indents the module, which changes the
  values of multi-line string literals (docstrings); fixed with a
  tokenize-based indent that leaves multi-line string continuation lines
  unindented, so the comparison is now exact with no normalisation.
- `uv.lock` generated (144,985 bytes, 32 packages).
- `selftest()` has 24 checks (not 22 as recorded earlier — the six
  manufacturer-ratio checks were added with the validation functions);
  all 24 pass, as do all 188 pytest tests.
- Playwright headless verification (`build-tools/playwright-check.mjs`,
  23 checks, all pass): Python ready; live self-test 24 of 24; no console
  errors (desktop and mobile); metric cards live (water, 20 gtt/mL,
  100 mL/h: tip radius 1.586 mm, drop volume 0.0500 mL, 20.0 drops/mL,
  33.3 drops/min, 8.3 drops in 15 s, 100% delivered); flow panel live
  (20G, h = 0.8 m, wide open: 6082.4 mL/h, Re 2689); comparison, deck, and
  manufacturer tables 7/7/6 rows; both Plotly figures rendered; all 8 tabs
  render; `?selftest` sets `data-selftest="pass"`; mobile 390 px has no
  horizontal scroll (scrollWidth 390). Screenshots inspected at desktop
  and mobile widths (App, Theory, Python tabs): no overlaps, margins and
  spacing clean.
- Headless-browser environment notes: the Meta Chromium at
  `/opt/meta-chromium/chrome` refuses to start under Playwright ("Hatch
  WebGL domain policy is required for browser startup"), so the check uses
  Playwright's own Chromium headless shell (`npx playwright install
  chromium`). Headless Chromium cannot tunnel through this VM's egress
  proxy (`ERR_TUNNEL_CONNECTION_FAILED` for cdn.jsdelivr.net, even with
  the proxy configured), so the check serves the CDN assets from a local
  mirror (`LOCAL_CDN=/tmp/cdn-mirror`, Pyodide 0.26.4 full + KaTeX 0.16.11
  CSS and fonts, downloaded with curl) via route interception; only the
  asset origin is stubbed. The CDN URLs themselves were verified with
  curl (pyodide.js 200, KaTeX CSS 200). The page's own error path was
  observed working: with no network it reports "Python failed to load:
  the Pyodide loader did not arrive (check the network connection)."
- **Deviations decided (to report, not in the artefact):** Pyodide on the
  main thread with async `loadPyodide()` instead of the example's worker
  pattern — the closed-form model evaluates in milliseconds, no
  background compute is needed, async load keeps the UI responsive; the
  AGENTS.md section 8 worker rules therefore do not apply. KaTeX
  pre-rendered at build time via node + katex (same as the example), so
  only the CSS loads from CDN at runtime.

## Resumed build (2026-11-30, in progress)

- Environment: `uv` 0.13.10 installed (`$HOME/.local/bin/uv`); `uv venv`
  created; marimo 0.26.0 and pytest installed in `.venv` (verified by
  import). `uv.lock` not yet generated.
- Assets: Plotly 2.35.2 downloaded to `web/assets/plotly.min.js`
  (4,558,696 bytes, header confirms v2.35.2, MIT licence). KaTeX 0.16.11
  installed via npm in `build-tools/`; build-time rendering verified
  (`k.renderToString` with `throwOnError: true`).
- Example-page pattern verified from
  `https://chetools.github.io/claude/packed-bed-runaway/` (5,745,872 bytes,
  saved at `/tmp/example-page.html`): KaTeX CSS from CDN, Pyodide loader
  from CDN loaded inside a Web Worker, Plotly inlined, no KaTeX JS at
  runtime (math pre-rendered at build time).
- **Python reference written:** `python/iv_drip.py` (~20 KB, 566 lines) —
  Harkins-Brown factor, Kell water density, temperature model, liquid
  properties, tip calibration, Tate drop volume / drops-per-mL /
  drops-per-min / drops-in-15-s / delivered fraction / comparison table,
  Poiseuille resistances / clamp / flow / Re / time-to-empty / prescription
  closure / drops-per-min-from-flow, deck and manufacturer validation data
  and functions, `selftest()` with 22 checks. **All 22 self-test checks
  pass; 188 pytest tests pass** (`tests/test_iv_drip.py`, includes
  whole-range sweep: Tate T in {0, 20, 40} C x factor {15, 20, 60} x rate
  {1, 100, 1000} mL/h x 7 liquids; Poiseuille gauge 14-24 x height
  {0.1, 0.3, 0.8, 1.0, 2.0} m x closure {0, 0.5, 0.9, 0.99}).
- **Kell density formula corrected a second time (2026-11-30):** the
  polynomial substituted for Kell during testing was numerically close
  at 0/20/40 C but was not Kell's formula and did not reproduce the
  density maximum at 4 C. The true Kell (1975) formula is a rational
  function (fifth-order polynomial divided by 1 + 16.87985e-3 t),
  Journal of Chemical and Engineering Data 20 (1975) 97-105, verified
  against the NIST ITS-90 paper (PMC4909168) and independent
  calculators. The module now implements the rational form: 999.840 /
  999.972 / 998.204 / 992.216 kg/m^3 at 0 / 4 / 20 / 40 C, with the
  density maximum at 4 C reproduced. All 188 pytest tests and all 22
  self-test checks still pass. Tate (1864) also verified: T. Tate, "On
  the magnitude of a drop of liquid formed under different
  circumstances", Philosophical Magazine Series 4, 27, 176-180.
- **Harkins-Brown shape corrected during testing:** the LCP polynomial
  falls from 1 at x = 0 to a minimum of about 0.597 near x = 0.85, then
  rises slowly (0.646 at x = 1.2). The first test assumed a monotonic
  fall; the test was wrong, not the code — the polynomial matches the
  Harkins-Brown tabulated 0.7208 at x = 0.31 (gives 0.729) and the Open
  STEM Lab 0.605-0.625 over x in [0.80, 1.07] (gives 0.598-0.625), and
  the review's own 1.95% maximum-deviation claim. The earlier note that
  psi reaches 0.5352 at x = 1.225 was a misreading of the review's table
  and is not used. Operating x in this project is 0.17-0.55, well inside
  the well-behaved region.
- **Deck validation (computed, 20 C, 20 gtt/mL, 100 mL/h):** water 20.00
  (deck 20.0, diff 0.00), saline 20.09 (20.1, -0.01), D5W 20.20 (20.2,
  +0.00), lactated Ringer's 20.05 (20.0, +0.05), plasma 28.44 (27.6,
  +0.84), whole blood 28.91 (26.7, +2.21), lipid 39.14 (36.9, +2.24)
  drops/mL. Delivered fractions: water 100%, saline 99.5%, D5W 99.0%,
  LR 99.8%, plasma 70.3% (deck 73%), blood 69.2% (deck 75%), lipid
  51.1% (deck 54%). The blood and lipid differences come from the
  literature gamma (55 and 39 mN/m) versus the deck-implied values
  (about 58 and about 37 mN/m under the full HB iteration) and from the
  HB iteration itself. Not tuned; reported as computed.
- **Manufacturer validation (computed, h = 1.0 m, saline, wide open):**
  14G 472.2 (MedSource 297, FDA 300, ratio 1.59, Re 5895 turbulent),
  16G 384.4 (220, 220, 1.75, Re 5826), 18G 240.7 (94, 105, 2.56,
  Re 5108), 20G 130.1 (61, 65, 2.13, Re 3452), 22G 60.7 (36, 35, 1.69,
  Re 2148), 24G 40.0 (20, 20, 2.00, Re 1700 laminar). Ratios 1.59-2.56,
  as expected: Poiseuille is an upper bound at wide-open flow.

## Marimo notebook (done 2026-11-30)

- Source notebook `notebook/iv-drip.py` (both models, PEP 723 header
  marimo + plotly, in-notebook installer cell, cell discipline). The
  `marimo check --fix` formatter was run; its canonical output was kept
  except the installer dependency edge, which is restored with a guard
  clause so the setup cell runs only after the installer cell.
- Verification battery on the source notebook: `marimo check --strict`
  exit 0 (no issues); `marimo export script` parses; `marimo export
  html` runs headlessly with no cell failures and the outputs present
  (tip radius 1.586 mm, 14G model flow 472.2 mL/min, blood 28.91
  drops/mL, drop volume 0.0500 mL). Two real bugs found and fixed by the
  battery: the notebook imported `compare_all_liquids` (the function is
  `comparison_table`) and read a `drops_in_15_s` key that
  `comparison_table` does not return (drops in 15 s is drops/min / 4).
  The headless export run is the headless logic run (real widgets at
  default values); no WASM export of the notebook is done, so the
  browser-incompatible-import check is not triggered (imports are
  marimo, plotly, math, sys, subprocess, pathlib only).
- `build.py` generates the self-contained variant (module inlined,
  AST-verified) and the pre-run read-only HTML export; the battery is
  re-run on the variant file itself (see "Build complete").

## Completed before the pause

- Cloned `clelanaf/iv-drip-ai-project` to `~/workspace/iv-drip-ai-project/` (main at
  `1761af6`, README.md only). GitHub read access verified via `get_file_contents`.
  `git ls-remote` shows only the `main` branch; no `gh-pages` branch exists yet.
- `pyproject.toml` and `.gitignore` written (venv, `__pycache__`, `dist/`,
  `build-tools/node_modules/`, `.pytest_cache/`).
- Example-page pattern checked at `https://chetools.github.io/claude/packed-bed-runaway/`:
  KaTeX CSS from CDN (`katex@0.16.11`), Pyodide loader from CDN
  (`pyodide/v0.26.4/full/pyodide.js`, `loadPyodide()`), Plotly inlined in the
  single HTML file (page is 5.7 MB). Environment: Python 3.12.3, Node v24.22.1,
  `npx playwright` 1.65.1, Chromium at `/opt/meta-chromium/chrome`.

## Model decisions from the original brief (carried over, pending the revised brief)

- Closed-form Hagen–Poiseuille per segment, `R = 8 mu L / (pi r^4)`,
  `Q = dP / (R_catheter + R_tubing + R_clamp)`; `dP = rho g h - P_venous`,
  `P_venous = 7 mmHg` (about 933 Pa); `h` is the vertical distance from the
  fluid surface in the bag to the cannula tip.
- Catheter inner radii / lengths: 14G 0.85 mm / 45 mm; 16G 0.70 mm / 45 mm;
  18G 0.50 mm / 32 mm; 20G 0.40 mm / 32 mm; 22G 0.30 mm / 25 mm;
  24G 0.25 mm / 19 mm (nominal, uncited; `Q` scales as `r^4`).
- Giving-set tubing: `r = 1.5 mm`, `L = 1.8 m`. Roller clamp as a series
  resistance: compressed tubing segment, length 5 mm, radius
  `r_clamp = r_tubing * (1 - closure)`, closure in [0, 1).
- Fluids: 0.9% saline `rho = 1000 kg/m^3`, `mu = 1.0 mPa s`; blood
  `rho = 1060 kg/m^3`, `mu = 3.5 mPa s`, flagged approximate (shear-thinning,
  no Casson model).
- Drop factors: macro 15 and 20 gtt/mL, micro 60 gtt/mL. Tate's law
  `m g = 2 pi r gamma` in Theory. `Re = 2 rho Q / (pi r mu)`; laminar guard at
  `Re > 2000`. Prescription mode by inverting the resistance model.
- Validation: MedSource Labs ClearSafe Comfort BC flow rate sheet Rev.06
  (14G 297, 16G 220, 18G 94, 20G 61, 22G 36, 24G 20 mL/min) and FDA 510(k)
  K131555 (14G 300, 16G 220, 18G 105, 20G 65, 22G 35, 24G 20 mL/min), compared
  at `h = 1.0 m`, saline, wide open, with tubing and venous back-pressure.
- Page: one standalone HTML page, `dist/iv-drip-standalone.html`, fixed sidebar,
  metric cards, tabs App / Theory / Python / Comparison / Performance /
  "For Python readers" / Sources / Tests; Python-only calculations via Pyodide;
  no video or transcript sections (none exist yet); attribution lists the four
  group members with no contribution details.
- Publishing: source on `main`, built deliverables on `gh-pages` only
  (`.nojekyll`, root `index.html`, `iv-drip/iv-drip-standalone.html`,
  `iv-drip/iv-drip.py`); final URL
  `https://clelanaf.github.io/iv-drip-ai-project/iv-drip/`; verify by `cmp` of
  served bytes against build output.

## Tate's law property data — research 2026-11-30 (preparation for revised brief)

Verified sources for the drop-size simulator. The deck's drops/mL table is the reference dataset; the values below check it against literature.

- Water at 20 °C: gamma = 72.8 mN/m, rho = 998 kg/m^3.
- Whole blood surface tension at 20–22 °C: 55.89 ± 3.57 mN/m (Hrncir and Rosina, drop method, n = 71, 22 °C, PMID 9728499); pendant-drop study: male 53.45 ± 0.55, female 55.35 ± 1.74 mN/m; AIMS 2019: 52.8 ± 2.3 mN/m. Use gamma_blood ≈ 53–56 mN/m, rho ≈ 1060 kg/m^3. The deck's 26.7 drops/mL implies gamma ≈ 58 mN/m at constant correction factor, a few mN/m above the measured range.
- Plasma: no direct value retrieved; literature range about 50–55 mN/m; rho ≈ 1025 kg/m^3. The deck's 27.6 drops/mL implies gamma ≈ 54 mN/m at constant correction factor, at the high end of the range. Treat as approximate.
- Lipid emulsion 20% (Intralipid: 20% soybean oil, 1.2% egg yolk phospholipids, 2.25% glycerin, DailyMed label): no direct surface-tension value retrieved; expected about 30–40 mN/m (phospholipid surfactants); rho ≈ 990–1000 kg/m^3. The deck's 36.9 drops/mL implies gamma ≈ 39 mN/m. Plausible, unverified.
- Saline, D5W, lactated Ringer's: near-water gamma (about 72–73 mN/m) and rho (about 1000–1010 kg/m^3); the deck's 20.1 / 20.2 / 20.0 drops/mL are consistent with that.
- Harkins–Brown factor f (Phi): a function of r / V^(1/3), typically 0.6–1.0; gamma = m g / (2 pi r Phi). Wilkinson and Kidwell, J Colloid Interface Sci 1971;35:114–9, doi:10.1016/0021-9797(71)90158-9, give the correction curve.
- Deck table check: the drops/mL values are internally consistent with the drops/min and delivered-% columns at 100 mL/h, and consistent with literature gamma within a few mN/m for blood. The exact drops/mL numbers are the deck's (Claude's) values, labelled approximate in the deck; the page must keep that label unless the values are recomputed from cited gamma values.
