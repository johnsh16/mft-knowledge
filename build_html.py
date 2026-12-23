"""Build an HTML version of every guide: guides/<topic>.md becomes guides/<topic>.html.

    pip install markdown==3.11.4
    python build_html.py

Each page is one file with its style and images inside it, so it can be opened, emailed or
printed without the rest of the repository. Edit the Markdown, never the HTML.
"""

import base64
import html
import re
from pathlib import Path

import markdown

GUIDES = Path(__file__).resolve().parent / "guides"

# The colour of each guide's page: one for light screens, one for dark. Others get the default.
DEFAULT_ACCENT = ("#1a5fb4", "#8abaff")
ACCENTS = {
    "mft-overview": ("#765700", "#e2c25c"),
    "ftp-rfc959": ("#9a4a00", "#f5b272"),
    "ssh": ("#5b3fa8", "#bda8f5"),
    "sftp": ("#0b6e69", "#6fd0c8"),
    "ftp-vs-sftp": ("#1a5fb4", "#8abaff"),
    "http": ("#23703a", "#83d198"),
    "windows-calls": ("#3a4f9e", "#a5b6f7"),
    "scheduling-event-rules": ("#9b2f2a", "#f2a199"),
    "document-encoding": ("#a12a5e", "#f29bc1"),
}

STYLE = """
:root { color-scheme: light dark; --page: #ffffff; --text: #1f2933; --soft: #5b6875;
  --line: #d9dfe5; --panel: #f4f6f8; --link: #1a5fb4; --accent: ACCENT_LIGHT;
  --tint: color-mix(in srgb, var(--accent) 8%, var(--page)); }
@media (prefers-color-scheme: dark) { :root { --page: #14191f; --text: #e3e8ed;
  --soft: #a0acb8; --line: #36414c; --panel: #1f272f; --link: #8abaff; --accent: ACCENT_DARK; } }
* { box-sizing: border-box; }
html { scroll-padding-top: 1rem; }
body { margin: 0; border-top: .5rem solid var(--accent); background: var(--page); color: var(--text);
  font: 1.0625rem/1.65 system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main { max-width: 46rem; margin: 0 auto; padding: 3rem 1.25rem 5rem; overflow-wrap: break-word; }
h1, h2, h3 { line-height: 1.25; text-wrap: balance; }
h1 { font-size: 2.4rem; letter-spacing: -.015em; margin: 0 0 .5rem; }
h1 + p { color: var(--soft); margin-top: 0; }
h2 { font-size: 1.5rem; margin: 3.5rem 0 .75rem; }
h2::before { content: ""; display: block; width: 2.5rem; height: .25rem; margin-bottom: .75rem;
  border-radius: 2px; background: var(--accent); }
.tldr { margin: 1.75rem 0; padding: 1.25rem 1.5rem; border-radius: 10px; background: var(--tint);
  border: 1px solid color-mix(in srgb, var(--accent) 30%, var(--page)); }
.tldr > :first-child { margin: 0 0 .25rem; color: var(--accent); }
.tldr > p { margin: .25rem 0 1rem; }
.tldr ul { list-style: none; margin: 0; padding: 0; }
.tldr li { margin: 0; padding: .7rem 0; border-top: 1px solid color-mix(in srgb, var(--accent) 20%, var(--page)); }
.tldr li:last-child { padding-bottom: 0; }
.tldr li > strong:first-child { color: var(--accent); }
h3 { font-size: 1.15rem; margin: 2rem 0 .5rem; }
a { color: var(--link); text-underline-offset: .15em; }
li { margin: .35rem 0; }
code { font: .9em ui-monospace, Consolas, Menlo, monospace; background: var(--panel);
  border-radius: 4px; padding: .1em .3em; }
pre { background: var(--panel); border: 1px solid var(--line); border-radius: 8px;
  padding: 1rem; overflow-x: auto; line-height: 1.5; }
pre code { background: none; padding: 0; }
.table { overflow-x: auto; margin: 1.25rem 0; }
table { border-collapse: collapse; width: 100%; font-size: .95rem; line-height: 1.45; }
th, td { text-align: left; vertical-align: top; padding: .55rem .75rem;
  border-bottom: 1px solid var(--line); overflow-wrap: normal; }
th { background: var(--tint); border-bottom: 2px solid var(--accent); }
figure { margin: 1.75rem 0; }
img { display: block; width: 100%; height: auto; background: #ffffff;
  border: 1px solid var(--line); border-radius: 8px; }
figcaption { color: var(--soft); font-size: .95rem; margin-top: .5rem; }
nav { border: 1px solid var(--line); border-radius: 8px; padding: .75rem 1.25rem; margin: 2rem 0; }
nav summary { font-weight: 600; cursor: pointer; }
nav ul { margin: .5rem 0 .25rem; padding-left: 1.25rem; }
@media print { body { border-top: 0; } nav { display: none; } main { max-width: none; padding: 0; }
  .tldr, figure, tr, pre { break-inside: avoid; } h2, h3 { break-after: avoid; } }
"""

PAGE = """<!DOCTYPE html>
<!-- Built by build_html.py from {source}. Edit that file, not this one. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{style}</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def embed_image(match):
    image = GUIDES / match[1]
    data = base64.b64encode(image.read_bytes()).decode("ascii")
    return f'src="data:image/png;base64,{data}"'


def build(source):
    converter = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"])
    body = converter.convert(source.read_text(encoding="utf-8"))
    title = html.unescape(re.sub(r"<.*?>", "", re.search(r"<h1.*?>(.*?)</h1>", body)[1]))

    # The quotation that opens a guide with "TL;DR" is its summary box.
    body = re.sub(
        r"<blockquote>\s*(<p><strong>TL;DR</strong></p>.*?)</blockquote>",
        r'<aside class="tldr">\1</aside>',
        body,
        count=1,
        flags=re.DOTALL,
    )

    # A picture followed by a paragraph in italics is a diagram and its caption.
    body = re.sub(
        r"<p>(<img [^>]*>)</p>\s*<p><em>(.*?)</em></p>",
        r"<figure>\1<figcaption>\2</figcaption></figure>",
        body,
    )
    body = re.sub(r'src="(images/[^"]+\.png)"', embed_image, body)
    # Links between guides stay inside the HTML versions.
    body = re.sub(r'href="([\w-]+)\.md(#[^"]*)?"', r'href="\1.html\2"', body)
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")

    sections = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    items = "\n".join(f'<li><a href="#{name}">{text}</a></li>' for name, text in sections)
    contents = f"<nav><details open><summary>Contents</summary>\n<ul>\n{items}\n</ul></details></nav>\n"
    body = body.replace("<h2 ", contents + "<h2 ", 1)

    light, dark = ACCENTS.get(source.stem, DEFAULT_ACCENT)
    style = STYLE.replace("ACCENT_LIGHT", light).replace("ACCENT_DARK", dark)

    target = source.with_suffix(".html")
    page = PAGE.format(source=f"guides/{source.name}", title=html.escape(title), style=style, body=body)
    target.write_text(page, encoding="utf-8", newline="\n")
    print(f"guides/{target.name}")


if __name__ == "__main__":
    for guide in sorted(GUIDES.glob("*.md")):
        build(guide)
