#!/usr/bin/env python3
"""Build the IV drip standalone page, the self-contained notebook, and the
pre-run notebook export.

Usage: python build.py [--output-dir dist]

Steps, in order (any failure stops the build with an explicit message):
1. Run the pytest suite; the summary is baked into the Tests tab.
2. Verify the display wrapper against the reference implementation.
3. Render KaTeX math in the template at build time (node + katex).
4. Substitute placeholders: Plotly, the reference, the wrapper, the test
   summary, the embedded fonts, the embedded images, and the video
   transcript. No placeholder may remain.
5. Extract the embedded Python from the built page and parse it.
6. Verify citations: every in-text citation resolves to exactly one
   bibliography entry, and every entry is cited.
7. Generate the self-contained notebook variant (reference module inlined,
   AST-verified against the source of truth).
8. Run the marimo verification battery on the variant, and produce the
   pre-run read-only HTML export.
9. Copy the presentation deck into the output.
10. Write the iv-drip/ redirect (iv-drip/index.html) so the page address
    opens the simulator, and the root redirect (index.html).
"""

import ast
import base64
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape as html_escape
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
PYTHON_DIR = PROJECT_ROOT / "python"
WEB_DIR = PROJECT_ROOT / "web"
NOTEBOOK_SRC = PROJECT_ROOT / "notebook" / "iv-drip.py"
DECK_SRC = PROJECT_ROOT.parent / "user" / "files" / "IV_Drip_Drop_Counting_AI_Project.pptx"
VENV_BIN = PROJECT_ROOT / ".venv" / "bin"


def fail(message):
    raise SystemExit("build failed: %s" % message)


def run(command, cwd=PROJECT_ROOT, input_text=None):
    result = subprocess.run(
        command,
        cwd=cwd,
        input=input_text,
        capture_output=True,
        text=True,
    )
    return result


def run_checked(command, what, cwd=PROJECT_ROOT, input_text=None):
    result = run(command, cwd=cwd, input_text=input_text)
    if result.returncode != 0:
        fail("%s failed:\n%s\n%s" % (what, result.stdout, result.stderr))
    return result


# ---------------------------------------------------------------------------
# 1. Pytest suite
# ---------------------------------------------------------------------------

def run_pytest():
    result = run([str(VENV_BIN / "python"), "-m", "pytest", "tests/", "-q"])
    if result.returncode != 0:
        fail("pytest failed:\n%s\n%s" % (result.stdout, result.stderr))
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    summary = lines[-1] if lines else "no tests ran"
    print("pytest: %s" % summary)
    return summary


# ---------------------------------------------------------------------------
# 2. Display wrapper verification
# ---------------------------------------------------------------------------

def verify_wrapper():
    sys.path.insert(0, str(PYTHON_DIR))
    import iv_drip

    wrapper_path = WEB_DIR / "page-wrapper.py"
    wrapper_text = wrapper_path.read_text(encoding="utf-8")
    namespace = dict(vars(iv_drip))
    exec(compile(wrapper_text, str(wrapper_path), "exec"), namespace)
    app_tate = namespace["app_tate"]
    app_flow = namespace["app_flow"]
    app_tate_table = namespace["app_tate_table"]
    app_tate_figure = namespace["app_tate_figure"]
    app_flow_figure = namespace["app_flow_figure"]

    tate = app_tate("water", 20.0, 20.0, 100.0)
    radius_m = iv_drip.calibrate_tip_radius_m(20.0)
    checks = [
        ("tip_radius_mm", tate["tip_radius_mm"], radius_m * 1.0e3),
        ("drop_volume_ml", tate["drop_volume_ml"],
         iv_drip.drop_volume_m3("water", 20.0, radius_m) * 1.0e6),
        ("drops_per_ml", tate["drops_per_ml"],
         iv_drip.drops_per_ml("water", 20.0, radius_m)),
        ("drops_per_min", tate["drops_per_min"],
         iv_drip.drops_per_min("water", 20.0, radius_m, 100.0)),
        ("delivered_percent", tate["delivered_percent"],
         100.0 * iv_drip.delivered_fraction("water", 20.0, radius_m, 20.0)),
    ]
    for name, got, expected in checks:
        if abs(got - expected) > 1e-9 * max(1.0, abs(expected)):
            fail("wrapper %s = %r, expected %r" % (name, got, expected))
    table = app_tate_table(20.0, 20.0, 100.0)
    if len(table) != 7 or abs(table[0]["drops_per_ml"] - 20.0) > 1e-9:
        fail("wrapper app_tate_table is wrong")
    figure = app_tate_figure(20.0)
    if len(figure["series"]) != 7 or len(figure["temps"]) != 21:
        fail("wrapper app_tate_figure is wrong")
    flow = app_flow(20, "saline", 0.8, 0.0, 1000.0, 100.0, 20.0, 20.0)
    if abs(flow["flow_ml_per_h"]
           - iv_drip.flow_rate_ml_per_h(20, "saline", 0.8, 0.0)) > 1e-9:
        fail("wrapper app_flow is wrong")
    flow_mu = app_flow(20, "saline", 0.8, 0.0, 1000.0, 100.0, 20.0, 20.0, 2.0)
    if abs(flow_mu["flow_ml_per_h"]
           - iv_drip.flow_rate_ml_per_h(
               20, "saline", 0.8, 0.0, viscosity_mpa_s=2.0)) > 1e-9:
        fail("wrapper app_flow viscosity override is wrong")
    if abs(flow_mu["flow_ml_per_h"] - 0.5 * flow["flow_ml_per_h"]) > 1e-9:
        fail("wrapper app_flow does not halve the flow at doubled viscosity")
    flow_figure = app_flow_figure()
    if len(flow_figure["gauges"]) != 6:
        fail("wrapper app_flow_figure is wrong")
    print("wrapper: outputs match direct reference calls")


# ---------------------------------------------------------------------------
# 3-6. Page build
# ---------------------------------------------------------------------------

def render_katex(template_text):
    result = run(
        ["node", str(PROJECT_ROOT / "build-tools" / "katex-render.js")],
        input_text=template_text,
    )
    if result.returncode != 0:
        fail("KaTeX rendering failed:\n%s\n%s" % (result.stdout, result.stderr))
    return result.stdout


def build_page(pytest_summary):
    template_path = WEB_DIR / "template.html"
    template_text = template_path.read_text(encoding="utf-8")
    html = render_katex(template_text)

    reference_text = (PYTHON_DIR / "iv_drip.py").read_text(encoding="utf-8")
    wrapper_text = (WEB_DIR / "page-wrapper.py").read_text(encoding="utf-8")
    plotly_text = (WEB_DIR / "assets" / "plotly.min.js").read_text(encoding="utf-8")

    # Embedded fonts (Space Grotesk headings, Inter body) as base64 data
    # URIs, so the standalone page needs no font download at runtime.
    fonts = {}
    for name, path in [
        ("inter", WEB_DIR / "assets" / "inter.woff2"),
        ("grotesk", WEB_DIR / "assets" / "space-grotesk.woff2"),
    ]:
        if not path.exists():
            fail("font not found at %s" % path)
        fonts[name] = base64.b64encode(path.read_bytes()).decode("ascii")

    # Embedded images as base64 data URIs, so the downloaded page still
    # shows them; the originals live in web/images/ for the record.
    # WebP at display width: the diagram is shown at most 760 px wide, so
    # a 1000 px WebP keeps the text crisp at a fraction of the PNG size.
    images = {}
    for name, path in [
        ("diagram", WEB_DIR / "images" / "diagram.webp"),
        ("nurse", WEB_DIR / "images" / "nurse.webp"),
    ]:
        if not path.exists():
            fail("image not found at %s" % path)
        images[name] = "data:image/webp;base64," + base64.b64encode(
            path.read_bytes()
        ).decode("ascii")

    # Verbatim YouTube auto-generated transcript: the source file holds the
    # transcript exactly as fetched from YouTube's transcript panel, with
    # a header block above the caption lines. Only the timestamped caption
    # lines are used, reproduced exactly; the header is dropped.
    transcript_path = PROJECT_ROOT / "video-transcript-youtube.txt"
    if not transcript_path.exists():
        fail("transcript not found at %s" % transcript_path)
    transcript_lines = transcript_path.read_text(encoding="utf-8").split("\n")
    try:
        first = next(
            i for i, line in enumerate(transcript_lines)
            if line.startswith("0:01")
        )
    except StopIteration:
        fail("transcript has no caption lines")
    transcript_text = html_escape(
        "\n".join(transcript_lines[first:]).strip("\n")
    )

    for name, text in [
        ("reference", reference_text),
        ("wrapper", wrapper_text),
        ("plotly", plotly_text),
    ]:
        if "</script" in text.lower():
            fail("embedded %s contains a closing script tag" % name)

    substitutions = {
        "@@PLOTLY_JS@@": plotly_text,
        "@@PY_REFERENCE@@": reference_text,
        "@@PY_WRAPPER@@": wrapper_text,
        "@@PYTEST_SUMMARY@@": pytest_summary,
        "@@FONT_INTER_B64@@": fonts["inter"],
        "@@FONT_GROTESK_B64@@": fonts["grotesk"],
        "@@IMG_DIAGRAM@@": images["diagram"],
        "@@IMG_NURSE@@": images["nurse"],
        "@@VIDEO_TRANSCRIPT@@": transcript_text,
    }
    for placeholder, text in substitutions.items():
        if placeholder not in html:
            fail("placeholder %s not found in template" % placeholder)
        html = html.replace(placeholder, text)
    leftover = re.findall(r"@@[A-Z_]+@@", html)
    if leftover:
        fail("unfilled placeholders remain: %s" % sorted(set(leftover)))

    # Extract the embedded Python from the finished page and parse it.
    for block_id, source_text in [
        ("py-reference", reference_text),
        ("py-wrapper", wrapper_text),
    ]:
        pattern = (
            r'<script type="text/plain" id="%s">(.*?)</script>' % block_id
        )
        match = re.search(pattern, html, re.DOTALL)
        if match is None:
            fail("embedded Python block %s missing from built page" % block_id)
        extracted = match.group(1)
        if extracted != source_text:
            fail("embedded Python block %s differs from its source" % block_id)
        try:
            ast.parse(extracted)
        except SyntaxError as exc:
            fail("embedded Python block %s has a syntax error: %s" % (block_id, exc))

    # Citation check: every in-text citation resolves to exactly one
    # bibliography entry, and every entry is cited.
    cited = set(re.findall(r'href="#ref-(\d+)"', html))
    defined = set(re.findall(r'id="ref-(\d+)"', html))
    if cited - defined:
        fail("citations without a bibliography entry: %s" % sorted(cited - defined))
    if defined - cited:
        fail("bibliography entries never cited: %s" % sorted(defined - cited))
    print("page: KaTeX rendered, placeholders filled, embedded Python "
          "parsed, %d citations resolve" % len(defined))
    return html


# ---------------------------------------------------------------------------
# 7. Self-contained notebook variant
# ---------------------------------------------------------------------------

def public_names(module_text):
    tree = ast.parse(module_text)
    names = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not target.id.startswith("_"):
                    names.add(target.id)
    return sorted(names)


def indent_preserving_strings(text, prefix="    "):
    """Indent code by prefix, without touching the continuation lines of
    multi-line string literals.

    A plain indent would add the prefix to the continuation lines of a
    triple-quoted string, changing the string value. The continuation
    lines are part of the literal, so leaving them unindented keeps the
    code valid and the string values exact.
    """
    import io
    import tokenize

    lines = text.split("\n")
    continuation = set()
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for tok in tokens:
            if tok.type == tokenize.STRING:
                start_row, end_row = tok.start[0], tok.end[0]
                if end_row > start_row:
                    for row in range(start_row + 1, end_row + 1):
                        continuation.add(row)
    except tokenize.TokenError:
        pass
    out = []
    for i, line in enumerate(lines, start=1):
        if line.strip() == "" or i in continuation:
            out.append(line)
        else:
            out.append(prefix + line)
    return out


def generate_notebook_variant():
    module_text = (PYTHON_DIR / "iv_drip.py").read_text(encoding="utf-8")
    source_text = NOTEBOOK_SRC.read_text(encoding="utf-8")
    lines = source_text.split("\n")
    marker_idx = next(
        (i for i, line in enumerate(lines) if "__INLINE_MODULE__" in line),
        None,
    )
    if marker_idx is None:
        fail("notebook marker __INLINE_MODULE__ not found")

    tree = ast.parse(source_text)
    func = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.lineno - 1 <= marker_idx <= node.end_lineno - 1:
            func = node
            break
    if func is None:
        fail("notebook cell containing the marker not found")
    if not func.body or not isinstance(func.body[-1], ast.Return):
        fail("notebook module cell does not end with a return statement")
    ret = func.body[-1]

    # Replace the cell body (everything between the def line and the return)
    # with the module text, indented into the cell. Continuation lines of
    # multi-line strings are left unindented so the string values are exact.
    inlined = indent_preserving_strings(module_text)
    new_lines = lines[: func.lineno] + inlined + lines[ret.lineno - 1 :]

    # Expand the return tuple to every public name the module defines, so
    # no name is bound in the cell but unreturned.
    names = public_names(module_text)
    return_text = "    return (\n" + "".join(
        "        %s,\n" % name for name in names
    ) + "    )"
    # The return statement spans ret.lineno-1 .. ret.end_lineno-1 in the
    # new line list (it follows the inlined block).
    ret_start = func.lineno + len(inlined)
    ret_end = ret_start + (ret.end_lineno - ret.lineno)
    new_lines[ret_start : ret_end + 1] = return_text.split("\n")
    variant_text = "\n".join(new_lines)

    # AST verification: the inlined block must be identical to the module.
    variant_tree = ast.parse(variant_text)
    variant_func = None
    for node in ast.walk(variant_tree):
        if isinstance(node, ast.FunctionDef) and any(
            isinstance(child, ast.FunctionDef)
            and child.name == "harkins_brown_factor"
            for child in ast.walk(node)
        ):
            variant_func = node
            break
    if variant_func is None:
        fail("inlined module cell not found in variant")
    inlined_body = variant_func.body[:-1]
    # Exact AST comparison: the string-preserving indent keeps every string
    # value identical, so no normalisation is needed.
    inlined_tree = ast.Module(body=inlined_body, type_ignores=[])
    module_tree = ast.parse(module_text)
    if ast.dump(inlined_tree, include_attributes=False) != ast.dump(
        module_tree, include_attributes=False
    ):
        fail("inlined module differs from python/iv_drip.py (AST mismatch)")
    if "import iv_drip" in variant_text or "sys.path" in variant_text:
        fail("variant still imports the repository-local module")
    if "__INLINE_MODULE__" in variant_text:
        fail("variant still contains the inline marker")
    print("notebook variant: module inlined and AST-verified "
          "(%d public names returned)" % len(names))
    return variant_text


# ---------------------------------------------------------------------------
# 8. Marimo battery on the variant
# ---------------------------------------------------------------------------

def run_marimo_battery(variant_path, output_dir):
    marimo = str(VENV_BIN / "marimo")
    run_checked(
        [marimo, "check", "--strict", str(variant_path)],
        "marimo check --strict on the variant",
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = Path(tmpdir) / "iv-drip-notebook.script.py"
        run_checked(
            [marimo, "export", "script", str(variant_path), "-o", str(script_path)],
            "marimo export script on the variant",
        )
        ast.parse(script_path.read_text(encoding="utf-8"))
    html_path = output_dir / "iv-drip-notebook.html"
    result = run(
        [marimo, "export", "html", str(variant_path), "-o", str(html_path),
         "--force"]
    )
    if result.returncode != 0 or "some cells failed" in result.stdout + result.stderr:
        fail("marimo export html on the variant failed:\n%s\n%s"
             % (result.stdout, result.stderr))
    print("marimo battery on the variant: check, script export, and "
          "pre-run HTML export all pass")


# ---------------------------------------------------------------------------
# 9-10. Outputs
# ---------------------------------------------------------------------------

def write_iv_drip_index(output_dir):
    path = output_dir / "iv-drip" / "index.html"
    path.write_text(
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta http-equiv=\"refresh\" content=\"0; "
        "url=iv-drip-standalone.html\">\n"
        "<title>IV drip AI project</title>\n</head>\n<body>\n"
        "<p><a href=\"iv-drip-standalone.html\">"
        "Counting drops from an IV drip</a></p>\n</body>\n</html>\n",
        encoding="utf-8",
    )
    if "url=iv-drip-standalone.html" not in path.read_text(encoding="utf-8"):
        fail("iv-drip/index.html does not redirect to the standalone page")


def write_root_index(output_dir):
    (output_dir / "index.html").write_text(
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta http-equiv=\"refresh\" content=\"0; "
        "url=iv-drip/iv-drip-standalone.html\">\n"
        "<title>IV drip AI project</title>\n</head>\n<body>\n"
        "<p><a href=\"iv-drip/iv-drip-standalone.html\">"
        "Counting drops from an IV drip</a></p>\n</body>\n</html>\n",
        encoding="utf-8",
    )
    # GitHub Pages must not run Jekyll on this branch: the page is a
    # pre-built static file, and Jekyll would ignore underscore-prefixed
    # paths.
    (output_dir / ".nojekyll").write_text("", encoding="utf-8")


def main():
    output_dir = PROJECT_ROOT / "dist"
    output_dir.mkdir(exist_ok=True)
    (output_dir / "iv-drip").mkdir(exist_ok=True)
    (output_dir / "docs").mkdir(exist_ok=True)

    pytest_summary = run_pytest()
    verify_wrapper()
    html = build_page(pytest_summary)
    (output_dir / "iv-drip" / "iv-drip-standalone.html").write_text(
        html, encoding="utf-8"
    )
    print("wrote dist/iv-drip/iv-drip-standalone.html (%d bytes)"
          % len(html.encode("utf-8")))

    variant_text = generate_notebook_variant()
    variant_path = output_dir / "iv-drip" / "iv-drip.py"
    variant_path.write_text(variant_text, encoding="utf-8")
    print("wrote dist/iv-drip/iv-drip.py (%d bytes)"
          % len(variant_text.encode("utf-8")))
    run_marimo_battery(variant_path, output_dir / "iv-drip")
    # marimo export leaves a session cache beside the notebook; it is a
    # build side effect, not a deliverable.
    shutil.rmtree(output_dir / "iv-drip" / "__marimo__", ignore_errors=True)

    if not DECK_SRC.exists():
        fail("deck not found at %s" % DECK_SRC)
    shutil.copyfile(
        DECK_SRC,
        output_dir / "docs" / "IV_Drip_Drop_Counting_AI_Project.pptx",
    )
    print("copied deck to dist/docs/")
    write_iv_drip_index(output_dir)
    write_root_index(output_dir)
    print("build complete: dist/")


if __name__ == "__main__":
    main()
