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

STYLE = """
:root { color-scheme: light dark; --page: #ffffff; --text: #1f2933; --soft: #5b6875;
  --line: #d9dfe5; --panel: #f4f6f8; --link: #1a5fb4; }
@media (prefers-color-scheme: dark) { :root { --page: #14191f; --text: #e3e8ed;
  --soft: #a0acb8; --line: #36414c; --panel: #1f272f; --link: #8abaff; } }
* { box-sizing: border-box; }
html { scroll-padding-top: 1rem; }
body { margin: 0; background: var(--page); color: var(--text);
  font: 1.0625rem/1.65 system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main { max-width: 46rem; margin: 0 auto; padding: 3rem 1.25rem 5rem; overflow-wrap: break-word; }
h1, h2, h3 { line-height: 1.25; text-wrap: balance; }
h1 { font-size: 2.1rem; margin: 0 0 .5rem; }
h1 + p { color: var(--soft); margin-top: 0; }
h2 { font-size: 1.5rem; margin: 3rem 0 .75rem; }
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
th { background: var(--panel); }
figure { margin: 1.75rem 0; }
img { display: block; width: 100%; height: auto; background: #ffffff;
  border: 1px solid var(--line); border-radius: 8px; }
figcaption { color: var(--soft); font-size: .95rem; margin-top: .5rem; }
nav { border: 1px solid var(--line); border-radius: 8px; padding: .75rem 1.25rem; margin: 2rem 0; }
nav summary { font-weight: 600; cursor: pointer; }
nav ul { margin: .5rem 0 .25rem; padding-left: 1.25rem; }
@media print { nav { display: none; } main { max-width: none; padding: 0; }
  figure, tr, pre { break-inside: avoid; } h2, h3 { break-after: avoid; } }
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

    target = source.with_suffix(".html")
    page = PAGE.format(source=f"guides/{source.name}", title=html.escape(title), style=STYLE, body=body)
    target.write_text(page, encoding="utf-8", newline="\n")
    print(f"guides/{target.name}")


if __name__ == "__main__":
    for guide in sorted(GUIDES.glob("*.md")):
        build(guide)
