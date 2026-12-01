// Render KaTeX math in an HTML template at build time.
//
// Reads HTML from stdin, replaces \(...\) (inline) and \[...\] (display)
// with KaTeX HTML, and writes the result to stdout. <script>...</script>
// blocks are left untouched, so math is only rendered in prose.
// Exits non-zero on any KaTeX error (throwOnError) or any leftover
// delimiter: an unrendered equation is a build failure, never a silent
// skip.
const katex = require("katex");
const fs = require("fs");

const html = fs.readFileSync(0, "utf-8");
const parts = html.split(/(<script[\s\S]*?<\/script>)/g);

for (let i = 0; i < parts.length; i++) {
  if (parts[i].startsWith("<script")) {
    continue;
  }
  // The template is HTML, so < and > inside math are written as entities;
  // decode them for KaTeX, which needs the raw characters.
  const decode = (tex) =>
    tex.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  parts[i] = parts[i].replace(/\\\(([\s\S]*?)\\\)/g, (match, tex) => {
    return katex.renderToString(decode(tex), { throwOnError: true, displayMode: false });
  });
  parts[i] = parts[i].replace(/\\\[([\s\S]*?)\\\]/g, (match, tex) => {
    return katex.renderToString(decode(tex), { throwOnError: true, displayMode: true });
  });
  if (parts[i].includes("\\(") || parts[i].includes("\\[")) {
    console.error("katex-render: unrendered math delimiter remains in template prose.");
    process.exit(1);
  }
}

process.stdout.write(parts.join(""));
