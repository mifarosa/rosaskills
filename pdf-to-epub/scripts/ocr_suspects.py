#!/usr/bin/env python3
"""List likely OCR errors in a Markdown book and propose corrections.

Usage: ocr_suspects.py book.md report.tsv [--dict /path/tr_TR]

Report columns: kind, count, word, candidates, context
  kind = unknown  -> word not in the Hunspell dictionary (names, loanwords or OCR damage)
  kind = realword -> valid word that is probably an OCR misread (e.g. "duygulan" for "duyguları")
Candidates come from common OCR confusions and are ranked by how often the
candidate appears elsewhere in the book. They are suggestions only: every
line must be checked against its context before it goes into fixes.json.
"""
import argparse
import collections
import re

from spylls.hunspell import Dictionary

ap = argparse.ArgumentParser()
ap.add_argument("md")
ap.add_argument("out")
ap.add_argument("--dict", default="/home/claude/hunspell-tr/tr_TR")
args = ap.parse_args()

d = Dictionary.from_files(args.dict)
text = re.sub(r"<!-- p:\d+ -->", "", open(args.md, encoding="utf-8").read())
TOKEN = r"[^\s\"'“”‘’().,;:?!«»…\-–—*#/\[\]]+"
freq = collections.Counter(re.findall(TOKEN, text))
B, E = r"(?<![\wçğıöşüÇĞİÖŞÜ])", r"(?![\wçğıöşüÇĞİÖŞÜ])"

# (seen in OCR, intended)
CONF = [
    ("nn", "rm"), ("nn", "rr"), ("nn", "rn"), ("n", "r"), ("n", "rı"), ("an", "arı"), ("lan", "ları"),
    ("ru", "m"), ("rn", "m"), ("nı", "m"), ("ın", "m"), ("ıu", "m"), ("ıı", "n"), ("rı", "n"), ("iı", "n"),
    ("ıi", "ü"), ("ii", "ü"), ("u", "m"), ("u", "ı"), ("ı", "l"), ("1", "l"), ("l", "ı"), ("h", "lı"),
    ("~", "i"), ("~", "ı"), ("~", ""), ("_", ""), ("J", "ğ"), ("J", "l"), ("1J", "z"), ("m1", "rm"),
    ("g", "ğ"), ("s", "ş"), ("c", "ç"), ("u", "ü"), ("o", "ö"), ("ı", "i"), ("i", "ı"), ("t", "f"),
    ("f", "t"), ("lı", "h"), ("li", "h"), ("ın", "ım"), ("ru", "ın"), ("iı", "m"), ("ıı", "m"),
]
REAL = [("lan", "ları"), ("lann", "ların"), ("yn", "yrı"), ("nl", "rıl"), ("an", "arı")]


def valid(w):
    if re.fullmatch(r"\d+", w):
        return True
    return d.lookup(w) or d.lookup(w.replace("I", "ı").replace("İ", "i").lower())


def edits(w, table):
    out = set()
    for a, b in table:
        i = w.find(a)
        while i >= 0:
            out.add(w[:i] + b + w[i + len(a):])
            i = w.find(a, i + 1)
    out.discard("")
    return out


def context(w):
    """First whole-word use of w with up to 40 / 30 characters around it, within its line.

    Finds the word first and slices around it: a pattern that starts with .{0,40} makes the
    regex engine backtrack at every position of the book, which took seconds per word."""
    m = re.search(B + re.escape(w) + E, text)
    if not m:
        return ""
    line_start = text.rfind("\n", 0, m.start()) + 1
    line_end = text.find("\n", m.end())
    if line_end < 0:
        line_end = len(text)
    return text[max(line_start, m.start() - 40):min(line_end, m.end() + 30)].replace("\t", " ")


rows = []
for w, n in freq.items():
    if not valid(w):
        if re.search(r"[A-ZÇĞİÖŞÜ]{2}", w):
            cands = []
        else:
            e1 = edits(w, CONF)
            cands = [c for c in e1 if valid(c)]
            if not cands:
                cands = [c for x in e1 for c in edits(x, CONF) if valid(c)]
            cands = sorted(set(cands), key=lambda c: (-freq.get(c, 0), abs(len(c) - len(w))))[:4]
        rows.append(("unknown", n, w, " | ".join(cands), context(w)))
    elif len(w) >= 4:
        # real-word suspects: candidate is valid AND used elsewhere in the book
        cands = [c for c in edits(w, REAL) if valid(c) and freq.get(c, 0) > 0]
        # plural "-ları/-leri" read as "-lan/-len" (torbalan -> torbaları), even if unseen elsewhere
        if re.search(r"l[ae]n$", w) and valid(w[:-1] + ("rı" if w[-2] == "a" else "ri")) and valid(w[:-1] + "r"):
            cands.append(w[:-1] + ("rı" if w[-2] == "a" else "ri"))
        if cands:
            rows.append(("realword", n, w, " | ".join(sorted(set(cands))), context(w)))

rows.sort(key=lambda r: (r[0] != "unknown", -r[1]))
with open(args.out, "w", encoding="utf-8") as f:
    f.write("kind\tcount\tword\tcandidates\tcontext\n")
    for r in rows:
        f.write("\t".join(map(str, r)) + "\n")

# symbols stuck inside words (~, <, •, ::, c; ...) are listed too
odd = collections.Counter(re.findall(r"\S*[A-Za-zçğıöşü][~;:(/<_•!|][A-Za-zçğıöşü.]\S*|\S*[~<•{}|\\]\S*", text))
with open(args.out, "a", encoding="utf-8") as f:
    for w, n in odd.most_common():
        f.write(f"symbol\t{n}\t{w}\t\t{context(w)}\n")
print(f"unique words {len(freq)}, unknown {sum(r[0] == 'unknown' for r in rows)}, "
      f"realword {sum(r[0] == 'realword' for r in rows)}, symbol {len(odd)}")
