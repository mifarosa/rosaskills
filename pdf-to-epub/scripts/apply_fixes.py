#!/usr/bin/env python3
"""Apply reviewed OCR fixes to the Markdown book.

Usage: apply_fixes.py book.md fixes.json

fixes.json:
{
  "phrases": [["seviyorn.m", "seviyorum"], ["Hiilii kimi", "Hâlâ kimi"]],   # exact substrings, applied first
  "words":   {"inançlanmızı": "inançlarımızı", "duygulan": "duyguları"},   # whole words only
  "headings": {"Ağnyı anlamak": "Ağrıyı anlamak"},                          # heading text (any level)
  "unheading": ["Son birkaç yıldır, kendi yayınevimi götürüyorum. İlkem"]     # false headings -> merged into next paragraph
}
Safe generic Turkish OCR rules (m1->rm, ~yor->iyor, yornm->yorum ...) run afterwards.
"""
import json
import re
import sys

md_path, fx_path = sys.argv[1], sys.argv[2]
s = open(md_path, encoding="utf-8").read()
fx = json.load(open(fx_path, encoding="utf-8"))
B, E = r"(?<![\wçğıöşüÇĞİÖŞÜ])", r"(?![\wçğıöşüÇĞİÖŞÜ])"

for a, b in fx.get("headings", {}).items():
    s = re.sub(r"^(#{1,6} )" + re.escape(a) + r"$", lambda m, b=b: m.group(1) + b, s, flags=re.M)
for h in fx.get("unheading", []):
    s = re.sub(r"^#{1,6} " + re.escape(h) + r"\n\n", lambda m, h=h: h + " ", s, flags=re.M)
for a, b in fx.get("phrases", []):
    s = s.replace(a, b)
for a, b in fx.get("words", {}).items():
    # A function replacement: a backslash in the fix must stay a backslash, not a group reference.
    s = re.sub(B + re.escape(a) + E, lambda m, b=b: b, s)

# generic, low-risk rules
L = "a-zçğıöşü"
s = re.sub(rf"(?<=[{L}])m1(?=[{L}])", "rm", s)
s = re.sub(rf"(?<=[{L}])~(?=y[oı])", "i", s)                    # gel~yor -> geliyor (check ı/i by hand)
s = re.sub(rf"(?<=[{L}])_(?=[{L}])", "", s)                      # taşı_yorum -> taşıyorum
s = re.sub(rf"(?<=[{L}])(yornm|yonım|yorn\.m)\b", "yorum", s)
s = re.sub(r"\b[lI1]O(?='|\b)", "10", s)
s = s.replace("�", "")
open(md_path, "w", encoding="utf-8").write(s)
print("applied", len(fx.get("phrases", [])), "phrases,", len(fx.get("words", {})), "words")
