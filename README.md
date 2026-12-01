# rosaskills

Claude skills by [mifarosa](https://github.com/mifarosa).

| Skill | What it does |
|-------|--------------|
| [pdf-to-epub](pdf-to-epub/) | Converts a PDF book (scanned/OCR'd ones too, especially Turkish) into a clean, reflowable EPUB: chapters, TOC, cover, running headers removed and OCR errors fixed by context. |
| [chrome-browser](chrome-browser/) | Controls a headless Chrome browser (Puppeteer scripts) to browse the web, scrape data and manage tabs. From [endcycles/chrome-browser-skill](https://github.com/endcycles/chrome-browser-skill). |
| [chrome-extension](chrome-extension/) | Builds Chrome extensions with Manifest V3: content scripts, service workers, messaging, CSP, storage, publishing. From [samber/cc-skills](https://github.com/samber/cc-skills) (MIT). |
| [chrome-ext-develop](chrome-ext-develop/) | Guides Chrome extension development through to Chrome Web Store submission prep (Japanese). The `develop` skill of `chrome-ext-toolkit` from [masayan1126/masayan-uni-code-plugins](https://github.com/masayan1126/masayan-uni-code-plugins). |

## Installing a skill

Each folder is a self-contained skill (`SKILL.md` + `scripts/`).
- **claude.ai / Claude app:** zip the skill folder and upload it under Settings → Capabilities → Skills.
- **Claude Code:** copy the folder into `~/.claude/skills/` (personal) or `.claude/skills/` (project).
