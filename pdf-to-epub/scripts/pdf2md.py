#!/usr/bin/env python3
"""Convert a (text or OCR'd) PDF into draft Markdown for EPUB building.

Usage: pdf2md.py book.pdf out.md [--start-page N] [--end-page N]

Heuristics (generic, tuned on Turkish/English trade books):
- running headers/footers: lines in the first/last 3 lines of a page whose
  letter-skeleton repeats on many pages, or lines that are only a page number
- paragraphs: first-line indent relative to the page's left margin
- scene breaks: 3+ blank lines in layout output -> "* * *"
- chapter openers: "Bölüm 3", "BÖLÜM ÜÇ", "Chapter 3", "Kısım 2"... -> "## "
  followed by the title block and an italic epigraph (centred lines)
- subheadings: short, unindented, unpunctuated lines -> "### "
- hyphenation and paragraphs split across pages are re-joined
Each page start is marked with <!-- p:N --> so suspicious spots can be
checked against the page image later.
"""
import argparse
import collections
import difflib
import re
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("pdf")
ap.add_argument("out")
ap.add_argument("--start-page", type=int, default=1)
ap.add_argument("--end-page", type=int, default=0)
args = ap.parse_args()

res = subprocess.run(["pdftotext", "-layout", args.pdf, "-"], capture_output=True, text=True)
if res.returncode != 0:
    sys.exit(f"pdftotext failed: {res.stderr.strip()}")
pages = res.stdout.split("\f")
if pages and not pages[-1].strip():
    pages.pop()  # pdftotext ends every page with a form feed
end = min(args.end_page or len(pages), len(pages))

CHAPTER_RE = re.compile(r"^\s*(B[öÖoO]L[üÜuU]M|Bölüm|Chapter|CHAPTER)\s*\S{0,12}\s*$")
PART_RE = re.compile(r"^\s*(K[ıI]S[ıI]M|Kısım|Part|PART)\s*\S{0,12}\s*$")
MATTER_RE = re.compile(r"^(Önsöz|Giriş|Son ?Söz|Sonsöz|Teşekkür\w*|Sunuş|Prolog|Epilog|Foreword|Preface|Introduction|Prologue|Epilogue|Afterword|Acknowledg\w*)\s*[/|]?.{0,6}$", re.I)
END_PUNCT = tuple('.!?:;…"\'»)”’')
SOFT = "\u00ad"


def skeleton(line):
    """Letters-only, case-folded, OCR-tolerant fingerprint of a line."""
    t = re.sub(r"[^a-zçğıöşü]", "", line.lower().replace("i̇", "i"))
    t = t.translate(str.maketrans("çğıöşü", "cgiosu"))
    return t[:10]


# 1) learn running headers: skeletons that recur at page edges
edge = collections.Counter()
for p in pages:
    ls = [l for l in p.split("\n") if l.strip()]
    for l in ls[:3] + ls[-3:]:
        k = skeleton(re.sub(r"^[\dIlOı|\s.]+|[\dIlOı|\s.]+$", "", l.strip()))
        if len(k) >= 4 and not CHAPTER_RE.match(l):
            edge[k] += 1
HEADER_KEYS = {k for k, n in edge.items() if n >= max(4, len(pages) * 0.08)}


def is_header(line):
    s = line.strip()
    if re.fullmatch(r"[\dIlOı|.\s-]{1,6}", s):
        return True
    if len(s) >= 60:
        return False
    k = skeleton(re.sub(r"^[\dIlOı|\s.]+|[\dIlOı|\s.]+$", "", s))
    if len(k) < 4:
        return False
    return any(difflib.SequenceMatcher(None, k, h).ratio() >= 0.7 for h in HEADER_KEYS)


def tr_title(s):
    """Title-case with Turkish dotted/dotless i rules."""
    low = s.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(w[:1].replace("i", "İ").upper() + w[1:] for w in low.split())


def clean(s):
    s = s.replace(SOFT, "").replace("·", "")
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"\s+([,.;:!?])", r"\1", s)


md, para = [], []


def flush():
    if not para:
        return
    out = ""
    for l in para:
        l = l.strip()
        if out.endswith(("-", SOFT)) and out[-2:-1].isalpha() and l[:1].islower():
            out = out[:-1] + l
        else:
            out = f"{out} {l}" if out else l
    md.extend([clean(out), ""])
    para.clear()


def last_block():
    """Last finished block in md, ignoring blank lines and page markers."""
    return next((b for b in reversed(md) if b and not b.startswith("<!--")), "")


def is_sub(s, indent, base, nxt):
    return (len(s) < 55 and indent - base < 2 and not s.endswith(END_PUNCT + (",", "-", SOFT))
            and s[:1].isupper() and len(s.split()) <= 8 and (not para or para[-1].strip().endswith(END_PUNCT))
            and nxt and not nxt.strip()[:1].islower())


for pno in range(args.start_page, end + 1):
    lines = [l.rstrip() for l in pages[pno - 1].split("\n")]
    # strip headers/footers at the page edges
    nz = [i for i, l in enumerate(lines) if l.strip()]
    for i in nz[:3] + nz[-2:]:
        if is_header(lines[i]):
            lines[i] = ""
    if not any(l.strip() for l in lines):
        continue
    md.append(f"<!-- p:{pno} -->")
    nz = [i for i, l in enumerate(lines) if l.strip()]

    first = lines[nz[0]].strip()
    # part opener ("KISIM 2" / "Part Two"): title + epigraph, whole page
    if PART_RE.match(first):
        flush()
        body = [clean(lines[i]) for i in nz]
        md += [f"# {tr_title(body[0])}: {tr_title(body[1]) if len(body) > 1 else ''}".rstrip(": "), ""]
        if len(body) > 2:
            md += [f"*{clean(' '.join(body[2:]))}*", ""]
        continue
    # front/back matter heading in capitals at the top of a page (ÖNSÖZ, GİRİŞ, SON SÖZ, EPILOGUE)
    if ((first.isupper() and len(first.split()) <= 4 and len(first) < 30 and not re.search(r"\d", first)
            and not CHAPTER_RE.match(first)) or MATTER_RE.match(first)):
        flush()
        heading = tr_title(re.sub(r"[/|].*$", "", first).strip())
        md += [f"# {heading}", ""]
        lines[nz[0]] = ""
        nz = nz[1:]
        if not nz:
            continue
    # chapter opener page
    if CHAPTER_RE.match(lines[nz[0]]):
        flush()
        k = nz[1] if len(nz) > 1 else nz[0]
        title = [lines[k].strip()]
        while k + 1 < len(lines) and lines[k + 1].strip():
            k += 1
            title.append(lines[k].strip())
        label = re.sub(r"([^\d\s])(\d)", r"\1 \2", clean(lines[nz[0]]))  # "Bölüm3" -> "Bölüm 3"
        md += [f"## {label}: {clean(' '.join(title))}", ""]
        rest, epi, j = lines[k + 1:], [], 0
        while j < len(rest):
            l = rest[j]
            if l.strip():
                if epi and len(l) - len(l.lstrip()) < 6:
                    break
                epi.append(l.strip())
            j += 1
        if epi:
            md += [f"*{clean(' '.join(epi))}*", ""]
        lines = rest[j:]

    text = [l for l in lines if l.strip()]
    if not text:
        continue
    base = min(len(l) - len(l.lstrip()) for l in text)
    blank, skip, seen_text = 0, -1, False
    for i, l in enumerate(lines):
        if i <= skip:
            continue
        if not l.strip():
            blank += 1
            continue
        indent, s = len(l) - len(l.lstrip()), l.strip()
        # Only a gap between two lines of the same page is a scene break; blank lines above the
        # first line are the top margin (or a running header that was just removed).
        if blank >= 3 and seen_text:
            flush()
            if not last_block().startswith(("#", "* * *")):
                md += ["* * *", ""]
        blank, seen_text = 0, True
        rest_nz = [x for x in range(i + 1, len(lines)) if lines[x].strip()]
        nxt = lines[rest_nz[0]] if rest_nz else ""
        # two-line subheading
        if (len(rest_nz) >= 2 and len(s) < 50 and indent - base < 2 and s[:1].isupper()
                and not s.endswith(END_PUNCT + (",", "-", SOFT)) and (not para or para[-1].strip().endswith(END_PUNCT))
                and len(nxt.strip()) < 35 and nxt.strip()[:1].islower() and not nxt.strip().endswith(END_PUNCT + (",",))
                and lines[rest_nz[1]].strip()[:1].isupper()):
            flush()
            md += [f"### {clean(s + ' ' + nxt.strip())}", ""]
            skip = rest_nz[0]
            continue
        if is_sub(s, indent, base, nxt):
            flush()
            md += [f"### {clean(s)}", ""]
            continue
        if indent - base >= 2 and para and para[-1].strip().endswith(END_PUNCT):
            flush()
        para.append(s)
flush()

out = "\n".join(md)
# paragraphs split by a page break: rejoin hyphenated words / lowercase continuations
out = re.sub(r"([A-Za-zçğıöşüÇĞİÖŞÜ])[-\u00ad]\.?\n\n(<!-- p:\d+ -->\n)?([a-zçğıöşü])", r"\1\2\3", out)
out = re.sub(r"([^\n.!?:\"”*#)>])\n\n(<!-- p:\d+ -->\n)?([a-zçğıöşü])", r"\1 \2\3", out)
out = re.sub(r" (<!-- p:\d+ -->)\n", r" \1 ", out)
# leftover in-line hyphenation ("öfkele- niriz")
out = re.sub(r"(?<![\w-])([A-Za-zÇĞİÖŞÜçğıöşü]{2,})[-\u00ad] ([a-zçğıöşü]{2,})", r"\1\2", out)
open(args.out, "w", encoding="utf-8").write(out)
print(f"pages {args.start_page}-{end}, headers learned: {len(HEADER_KEYS)}, "
      f"chapters: {out.count(chr(10) + '## ')}, subheads: {out.count(chr(10) + '### ')}")
