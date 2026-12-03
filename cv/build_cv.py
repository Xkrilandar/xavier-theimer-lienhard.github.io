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


ME = "X. Theimer-Lienhard"
RPR = ('<w:rPr><w:rFonts w:ascii="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman" '
       'w:hAnsi="Times New Roman"/>{b}<w:sz w:val="20"/><w:szCs w:val="20"/><w:rtl w:val="0"/></w:rPr>')


def run(text, bold=False):
    b = '<w:b w:val="1"/><w:bCs w:val="1"/>' if bold else ""
    return f'<w:r>{RPR.format(b=b)}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def cells(row):
    return re.findall(r"<w:tc>.*?</w:tc>", row, re.S)


def paras(xml):
    return re.findall(r"<w:p [^>]*>.*?</w:p>", xml, re.S)


def row_at(x, anchor):
    s, e = block(x, "tr", anchor)
    return x[s:e]


def with_label(row, label):
    return row.replace(cells(row)[0], label, 1)


def add_authors(x, title_anchor, authors):
    """Insert an author line (own name bold) under a publication title."""
    s, e = block(x, "p", title_anchor)
    head = x[s:e]
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", head, re.S).group(0)
    open_tag = re.match(r"<w:p [^>]*>", head).group(0)
    before, after = authors.split(ME)
    line = open_tag + ppr + run(before) + run(ME, bold=True) + run(after) + "</w:p>"
    return x[:e] + line + x[e:]


def set_para(x, starts_with, text):
    """Replace the whole text of the one paragraph whose text starts with
    starts_with (works when Word split the line across several runs)."""
    hits = [m for m in re.finditer(r"<w:p [^>]*>.*?</w:p>", x, re.S)
            if "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(0))).startswith(escape(starts_with))]
    assert len(hits) == 1, f"expected one paragraph starting {starts_with!r}, found {len(hits)}"
    m = hits[0]
    return x[:m.start()] + set_text(m.group(0), text) + x[m.end():]


def main():
    with zipfile.ZipFile(SRC) as z:
        files = {n: z.read(n) for n in z.namelist()}
    x = files[DOC].decode("utf-8")
    rels = files["word/_rels/document.xml.rels"].decode("utf-8")

    one_line_label = cells(row_at(x, ">PUBLICATIONS<"))[0]
    two_line_label = cells(row_at(x, ">TALKS AND<"))[0]
    empty_label = cells(row_at(x, "Global Digital Health Forum"))[0]

    # Contact: EPFL address.
    rels = replace(rels, "mailto:xavier.theimerlienhard@gmail.com", "mailto:xavier.theimer-lienhard@epfl.ch")
    x = replace(x, ">xavier.theimerlienhard@gmail.com<", ">xavier.theimer-lienhard@epfl.ch<")

    # Consistent wording.
    x = x.replace("fully-open", "fully open")
    x = replace(x, ">SwissAI Annual Meeting,", ">Swiss AI Annual Meeting,")

    # Education: the PhD first, with the advisor; the MSc row loses the label.
    msc = row_at(x, "MSc, Data Science")
    phd = msc
    content = cells(msc)[1]
    ps = paras(content)
    new_content = content.replace("".join(ps), ps[0] + set_text(ps[1], "PhD, Computer and Communication Sciences (EDIC), 2026–present")
                                  + set_text(ps[3], "Advisor: Prof. Annie Hartley"))
    phd = phd.replace(content, new_content)
    x = x.replace(msc, phd + with_label(msc, empty_label))

    # Awards and fellowships, after Education.
    award = plain_row(x, "Global Digital Health Forum", "EDIC Fellowship, EPFL, 2026", [])
    award = with_label(award, label_cell(two_line_label, ["AWARDS AND", "FELLOWSHIPS"]))
    s, _ = block(x, "tr", ">PROFESSIONAL<")
    x = x[:s] + award + x[s:]

    # Experience: before/after numbers, no unexplained gains, short internship.
    x = set_para(x, "Graduate Researcher, Meditron", "Semester Project Student, Meditron")
    x = replace(x, ">09/2024 – 04/2025<", ">10/2024 – 04/2025<")  # Yale start: October, as on the site
    x = set_para(x, "Scaled and debugged training",
                 "Scaled and debugged multi-node training of 8B to 70B models on the Alps supercomputer at CSCS")
    x = set_para(x, "Implemented GRPO",
                 "Distilled reasoning into Meditron-8B with SFT (MMLU-STEM 41.5 → 71.3, generative medical QA 55.4 → 66.2) and implemented GRPO-based RL")
    x = set_para(x, "Shipped an Electron app", "Built an Electron app that automates tender-document drafting")

    # Publications: venues, full titles' context, author lists.
    x = replace(x, ">, preprint, 2026<", ">, preprint under review, 2026<")
    x = set_para(x, "First fully open medical LLM",
                 "The pipeline applied to five fully open base models, with the clinician-vetted corpus, decontamination and training code released")
    x = replace(x, ">, AAAI GenAI4Health, 2025<", ">, AAAI GenAI4Health workshop, 2025<")
    x = replace(x, ">, ACL SIGHUM, 2023<", ">, LaTeCH-CLfL workshop (SIGHUM) at EACL, 2023<")
    x = add_authors(x, ">MeditronFO: An Auditable Pipeline for Clinical LLMs<",
                    "X. Theimer-Lienhard, M. El-Amin, F. Elhassan, S. Vaidya, V. Cartier-Negadi, D. Sasu, K. Keitel, "
                    "L. Klein†, M.-A. Hartley† († equal supervision)")
    # arXiv v3 (2026-12-02): retitled MeditronFO, authors as on arXiv
    x = add_authors(x, ">Fully Open Meditron: An Auditable Pipeline for Clinical LLMs<",
                    "X. Theimer-Lienhard, V. El Guedj, M. El-Amin, F. Elhassan, S. Vaidya, K. Keitel, D. Sasu, "
                    "L. Klein†, M.-A. Hartley† († equal supervision)")
    x = replace(x, ">Fully Open Meditron: An Auditable Pipeline for Clinical LLMs<",
                ">MeditronFO: An Auditable Pipeline for Clinical LLMs<")
    x = add_authors(x, ">Llama-3-Meditron: An Open-Weight Suite",
                    "A. Sallinen, A.-J. Solergibert, M. Zhang, G. Boyé, M. Dupont-Roc, X. Theimer-Lienhard, E. Boisson, "
                    "B. Bernath, H. Hadhri, A. Tran, T. Rabbani, T. Brokowski, Meditron Medical Doctor Working Group, "
                    "T. G. J. Rudner, M.-A. Hartley")
    x = add_authors(x, ">GPoeT: a Language Model",
                    "A. Popescu-Belis, À. R. Atrio, B. Bernath, E. Boisson, T. Ferrari, X. Theimer-Lienhard, G. Vernikos")

    # Teaching, before Student supervision.
    teaching = plain_row(x, "Global Digital Health Forum",
                         "Building Intelligent Global Health & Humanitarian Technologies (BiGHT), EPFL, Fall 2026",
                         ["Teaching assistant for Prof. Annie Hartley's course"])
    teaching = with_label(teaching, label_cell(one_line_label, ["TEACHING"]))
    s, _ = block(x, "tr", ">STUDENT<")
    x = x[:s] + teaching + x[s:]

    files[DOC] = x.encode("utf-8")
    files["word/_rels/document.xml.rels"] = rels.encode("utf-8")
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(main())
