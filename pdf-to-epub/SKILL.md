---
name: pdf-to-epub
description: Convert a PDF book (including scanned/OCR'd ones, especially Turkish) into a clean, reflowable EPUB with chapters, TOC, cover, and OCR typos fixed by context.
---

# PDF → EPUB (OCR-aware)

Turns a PDF book into a reflowable EPUB: running headers and page numbers removed, hyphenation and
page-split paragraphs rejoined, parts/chapters/subheadings detected, cover added, and OCR errors
corrected **by reading them in context** — that last step is what makes the result readable, so never skip it.

Talk to the user in Turkish; code comments stay in English. Keep them posted in one short line at each stage (it takes a while).

## 0. Setup (once per session)

```bash
which pdftotext pandoc pdftoppm || apt-get install -y poppler-utils pandoc
pip install --break-system-packages -q spylls
[ -d /home/claude/hunspell-tr ] || git clone -q --depth 1 https://github.com/tdd-ai/hunspell-tr.git /home/claude/hunspell-tr
mkdir -p /home/claude/pdf2epub && cd /home/claude/pdf2epub
```
Copy the three scripts from this skill's `scripts/` folder (`pdf2md.py`, `ocr_suspects.py`,
`apply_fixes.py`) into `/home/claude/pdf2epub/`. Work on a copy of the user's PDF, never the original.
For a non-Turkish book, use a matching Hunspell dictionary (`--dict`) or skip the dictionary step and review by reading.

## 1. Inspect the PDF

```bash
pdfinfo book.pdf
pdftotext -f 1 -l 8 book.pdf - | head -150      # title page, imprint, table of contents
```
- `Producer` like "Paper Capture" / scanner = scanned with an OCR text layer → expect many OCR errors.
- **No text at all** → OCR it first: `apt-get install -y ocrmypdf tesseract-ocr-tur` then
  `ocrmypdf -l tur --force-ocr book.pdf book_ocr.pdf` (use `-l eng` etc. for other languages).
- Note from the imprint/TOC: title, author, translator, publisher, year, and the **official chapter/part titles**.
- Find the first real content page (usually Önsöz/Giriş/Bölüm 1) → `--start-page`.
- Render 2–3 pages (`pdftoppm -r 60 -png -f N -l N`) and look at them: chapter opener layout, epigraphs,
  ornaments between sections, boxed quotes.
- Tell the user in one line what kind of PDF it is and that you're starting.

## 2. Draft Markdown

```bash
python3 pdf2md.py book.pdf book.md --start-page N
grep -n '^#' book.md          # check structure
```
Output marks: `#` part / front & back matter, `##` chapter (+ italic epigraph), `###` subheading,
`* * *` scene break, `<!-- p:N -->` page markers (keep them until the end; they let you find the page image).

Review the structure against the book's own TOC and fix with targeted edits (Python/sed on book.md):
- Chapter titles: prefer the TOC wording if the opener page is garbled; normalise "Bölüm3" style labels.
- Missing chapters/parts (opener in an unusual format) → add the heading by hand.
- Epigraph swallowed body text or body text became epigraph → fix (look at the page image).
- `###` lines that are really the first line of a paragraph (long, ends mid-sentence) → merge back.
- Leftover running headers (e.g. a garbled book title or author name inside a paragraph) → remove.
- Real dashes wrongly joined by the hyphenation rule (e.g. "söyleniyor- sadece") → restore.

## 3. Find OCR errors

```bash
python3 ocr_suspects.py book.md report.tsv      # ~1–2 min for a 200-page book
```
`report.tsv` has three kinds of rows:
- `unknown`: not in the dictionary — OCR damage **or** a correct name/loanword (AIDS, Louise, hükümet…). Leave correct ones alone.
- `realword`: a valid word that is probably a misread, mostly plural `-ları` read as `-lan`
  ("duygulan" → "duyguları", "Aynca" → "Ayrıca"). Many are genuinely correct (olan, sorulan, yalan) — decide each by context.
- `symbol`: stray `~ < • :: ; ( /` inside words ("sevg~yle", "c;adece" = "sadece", "on/an" = "onları").

Typical Turkish OCR confusions: `rı→n`, `rm→nn`, `m→rn/ru/nı/ın`, `ğ→g/J`, `ş→s`, `ı↔i`, `l→1/J`, `ü→ii`, `fi→fı`.

## 4. Decide fixes by context (the judgment step)

Go through **every** row. For each, read the context column (or `grep -o '.{60}WORD.{60}' book.md`) and choose
the correct word; the candidate column is only a hint and is often wrong. When unsure, find the page marker and
look at the page image: `pdftoppm -r 110 -png -f P -l P book.pdf pg` then Read the PNG.
Watch for tokens that are fragments of an apostrophe suffix (Tanrı'nın → `nın`) — those are fine.

Write all decisions to `fixes.json` (`phrases` for anything with punctuation or needing context,
`words` for whole-word swaps, `headings`, `unheading`) and apply:
```bash
python3 apply_fixes.py book.md fixes.json
python3 ocr_suspects.py book.md report.tsv      # re-run; repeat 4 until only names/loanwords remain
```
Also skim a few random paragraphs from each chapter by eye — the dictionary cannot see every real-word error.
Do not "fix" the printed book's own spelling choices or typos unless the user asks.

## 5. Build the EPUB

```bash
pdftoppm -r 200 -jpeg -jpegopt quality=88 -f 1 -l 1 book.pdf cover && mv cover-*.jpg cover.jpg   # cover page number may differ
python3 -c "import re;p='book.md';s=open(p).read();s=re.sub(r' ?<!-- p:\d+ --> ?',' ',s);s=re.sub(r'(?m)^ +| +$','',s);open(p,'w').write(re.sub(r'\n{3,}','\n\n',s).lstrip())"   # drop page markers
```
`meta.yaml`:
```yaml
---
title: <Kitap adı>
creator:
  - role: author
    text: <Yazar>
  - role: translator
    text: <Çevirmen>      # omit if none
publisher: <Yayınevi>
lang: tr-TR
date: "<yıl>"
...
```
`style.css`:
```css
body { font-family: serif; line-height: 1.5; }
p { margin: 0; text-indent: 1.2em; text-align: justify; }
h1, h2, h3 { text-align: left; hyphens: none; }
h1 { margin-top: 2em; text-align: center; }
h1 + p, h2 + p, h3 + p, hr + p { text-indent: 0; }
hr { border: none; text-align: center; margin: 1em 0; }
hr::after { content: "❧"; }
```
```bash
pandoc meta.yaml book.md -o "<Kitap_Adi>_<Yazar>.epub" --toc --toc-depth=2 --split-level=2 \
  --epub-cover-image=cover.jpg --css=style.css
```
(The tr-TR "translations" warning from pandoc is harmless.)

## 6. Verify and deliver

- Every XHTML in the EPUB parses (`zipfile` + `xml.dom.minidom`); word count is close to `pdftotext | wc -w`
  minus headers/TOC; headings list matches the book's TOC.
- Re-run `ocr_suspects.py` one last time.
- Send the EPUB with SendUserFile (and, if the user works from a folder on their computer, write it next to the PDF).
- Report briefly in Turkish: structure (parts/chapters), roughly how many OCR errors were fixed, and any honest
  caveats (rare misreads may remain; printed-book typos kept; chapter-title choices).
