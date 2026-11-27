"""Write the current CV as a .docx by editing the last hand-edited Word file.

    python3 cv/build_cv.py            # -> cv/Theimer-Lienhard_Xavier_CV.docx

CV_source.docx is the last version edited by hand (Google Docs / Word) and is
never modified. The changes made on top of it are the steps in main(). After
editing the output by hand again, save it as CV_source.docx and drop the steps
it already contains. New paragraphs and table rows are copies of existing ones
with the text swapped, so they keep the exact fonts, sizes, bullets and
spacing. Standard library only.
"""
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
SRC = HERE / "CV_source.docx"
OUT = HERE / "Theimer-Lienhard_Xavier_CV.docx"
DOC = "word/document.xml"


def block(x, tag, anchor):
    """Return (start, end) of the innermost <w:tag> element that contains anchor."""
    i = x.index(anchor)
    s = max(x.rfind(f"<w:{tag}>", 0, i), x.rfind(f"<w:{tag} ", 0, i))
    e = x.index(f"</w:{tag}>", i) + len(f"</w:{tag}>")
    return s, e


def set_text(xml, text):
    """Put text in the first <w:t> of a paragraph or cell and empty the others."""
    first = True

    def sub(m):
        nonlocal first
        t = escape(text) if first else ""
        first = False
        return f'<w:t xml:space="preserve">{t}</w:t>'

    return re.sub(r"<w:t[^>]*>[^<]*</w:t>", sub, xml)


def replace(x, old, new):
    assert x.count(old) == 1, f"expected one match for {old!r}, found {x.count(old)}"
    return x.replace(old, new)


def add_bullets_after(x, anchor, texts):
    """Insert bullet paragraphs after the bullet that contains anchor, in order."""
    s, e = block(x, "p", anchor)
    template = x[s:e]
    return x[:e] + "".join(set_text(template, t) for t in texts) + x[e:]


def entry_row(x, template_anchor, title, venue, bullets):
    """A table row like the one holding template_anchor (empty label cell,
    bold linked title + venue, then bullets), with new text."""
    s, e = block(x, "tr", template_anchor)
    row = x[s:e]
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.S)
    label, content = cells
    paras = re.findall(r"<w:p [^>]*>.*?</w:p>", content, re.S)
    head, bullet = paras[0], paras[1]
    runs = re.findall(r"<w:t[^>]*>[^<]*</w:t>", head)
    head = head.replace(runs[0], f'<w:t xml:space="preserve">{escape(title)}</w:t>', 1)
    head = head.replace(runs[1], f'<w:t xml:space="preserve">{escape(venue)}</w:t>', 1)
    new_content = content.replace(
        "".join(paras), head + "".join(set_text(bullet, b) for b in bullets)
    )
    assert new_content != content, "row template has unexpected paragraphs"
    return row.replace(content, new_content)


def plain_row(x, template_anchor, line, bullets):
    """A table row like the talk entry: one plain line, then bullets. Empty label."""
    s, e = block(x, "tr", template_anchor)
    row = x[s:e]
    label, content = re.findall(r"<w:tc>.*?</w:tc>", row, re.S)
    paras = re.findall(r"<w:p [^>]*>.*?</w:p>", content, re.S)
    new_content = content.replace(
        "".join(paras),
        set_text(paras[0], line) + "".join(set_text(paras[1], b) for b in bullets),
    )
    label_paras = re.findall(r"<w:p [^>]*>.*?</w:p>", label, re.S)
    empty_label = label.replace("".join(label_paras), set_text(label_paras[0], ""))
    return row.replace(label, empty_label).replace(content, new_content)


def label_cell(cell, lines):
    """A section label cell (one bold line per paragraph) with new lines."""
    paras = re.findall(r"<w:p [^>]*>.*?</w:p>", cell, re.S)
    assert len(paras) == len(lines), "label cell has a different number of lines"
    for p, line in zip(paras, lines):
        cell = cell.replace(p, set_text(p, line))
    return cell


def main():
    with zipfile.ZipFile(SRC) as z:
        files = {n: z.read(n) for n in z.namelist()}
    x = files[DOC].decode("utf-8")

    # Changes since CV_source.docx go here; none yet (November 2026 version).
    # Examples:
    #   x = replace(x, ">old text<", ">new text<")
    #   x = add_bullets_after(x, "Building AutoMOOVE", ["New bullet"])
    #   talk = plain_row(x, "Global Digital Health Forum", "Event, 2027, City, Country", ["Poster on X"])
    #   s, e = block(x, "tr", "Global Digital Health Forum"); x = x[:s] + talk + x[s:]

    files[DOC] = x.encode("utf-8")
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(main())
