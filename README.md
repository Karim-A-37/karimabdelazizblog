# Karim's Blog — Obsidian + Hugo Pipeline

Self-contained blog workspace at `d:\Projects\Blog` synced from your Obsidian vault at `D:\Obsidian`.

## Directory Layout

- `d:\Projects\Blog\.tools\` — Portable Hugo Extended (`v0.161.1`) and MinGit (ignored by Git).
- `d:\Projects\Blog\scripts\sync_obsidian.py` — Unified one-way Obsidian → Hugo sync & verifier.
- `d:\Projects\Blog\scripts\rebuild_obsidian_vault.py` — Vault reconstruction script.
- `d:\Projects\Blog\.github\workflows\build-public.yml` — GitHub Actions workflow that builds `public/` automatically on every push to `main`.
- `D:\Obsidian\`
  - `Home.md` & `Blog Dashboard.base` — Obsidian Bases dashboard (Table, Kanban pipeline, Series view, Drafts).
  - `posts/` — Study notes & blog posts (each top-level subfolder becomes a `series` automatically).
  - `projects/` — Project write-ups (e.g. `projects/wazuh/`).
  - `templates/` — `Blog Post.md`, `Series Note.md`, `Project Writeup.md`.

## Supported Obsidian Features

- **Images**: `![[image.png]]`, `![[image.png|650]]` (width preserved), `![[folder/image.png]]`, relative Markdown links.
- **Callouts**: `> [!tip] Title`, foldable `> [!faq]-` / `> [!info]+`.
- **Highlights**: `==text==` and colored `==🟢text==`, `==🔴text==`, etc.
- **Wikilinks**: `[[Other Note]]` or `[[Other Note|Alias]]` (auto-linked if published).
- **Diagrams & Math**: ```` ```mermaid ```` blocks and `$...$` / `$$...$$` LaTeX (loaded only on pages that use them).
- **Inline Tags**: `#tag` tokens are merged into Hugo frontmatter `tags`.

## Daily Commands (Run from `d:\Projects\Blog`)

- **Manual publish**: `.\Publish-Blog.ps1` (supports `-NoPush`, `-DryRun`, `-Message "..."`)
- **Local preview**: `.\Preview-Blog.ps1`
- **Enable background auto-publish**: `.\Setup-BlogWatcher.ps1` (runs `BlogWatcher.ps1` in zero-CPU kernel-event sleep mode via `Wait-Event` with a 15-second sliding quiet window after your last edit)
