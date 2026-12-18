# Report

| File | Purpose |
|---|---|
| `report.md` | Final report source written in Markdown for Obsidian. |
| `report.pdf` | PDF exported from Obsidian 1.15.1 (19 pages, A4). |
| `obsidian/ncs-print.css` | Print CSS snippet used for the export (page margins, fonts, tables, captions, page breaks). |

## How the PDF was exported

1. Put `report.md` and the images from `../docs/architecture/` and
   `../docs/screenshots/` into an Obsidian vault (the Markdown uses Obsidian
   embeds such as `![[01_system_architecture.png|640]]`, so image file names
   must stay unchanged).
2. Copy `obsidian/ncs-print.css` to `<vault>/.obsidian/snippets/` and enable
   `ncs-print` under **Settings → Appearance → CSS snippets**.
3. Open `report.md` in reading view and run **Export to PDF...** from the
   command palette.
4. Use these settings: A4, portrait, margin **Default**, downscale **100%**,
   **Include file name as title: off**.

The five diagrams embedded in the report (six sources are provided) are
PlantUML sources stored in `../docs/architecture/*.puml`. To regenerate
their PNG files:

```bash
PLANTUML_JAR=/path/to/plantuml.jar ../docs/architecture/render_diagrams.sh
```
