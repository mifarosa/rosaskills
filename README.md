# rosaskills

Claude skills by [mifarosa](https://github.com/mifarosa).

| Skill | What it does |
|-------|--------------|
| [pdf-to-epub](pdf-to-epub/) | Converts a PDF book (scanned/OCR'd ones too, especially Turkish) into a clean, reflowable EPUB: chapters, TOC, cover, running headers removed and OCR errors fixed by context. |

## Installing a skill

Each folder is a self-contained skill (`SKILL.md` + `scripts/`).
- **claude.ai / Claude app:** zip the skill folder and upload it under Settings → Capabilities → Skills.
- **Claude Code:** copy the folder into `~/.claude/skills/` (personal) or `.claude/skills/` (project).
