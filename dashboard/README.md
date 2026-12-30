# Karim's Blog Control Center

Offline local desktop app for managing **Karim's Blog** (`https://karimabdelazizblog.tech/`), syncing with **Obsidian (`D:\Obsidian`)**, and deploying via GitHub Actions.

## Launch
- Double-click **`Blog Dashboard.vbs`** in the repository root (`d:\Projects\Blog\Blog Dashboard.vbs`).
- Optional: Run `.\Create-Dashboard-Shortcut.ps1` once to create a Desktop shortcut.

## Pages & Tools
- **Overview**: Live site status, watcher status, GitHub Actions CI status, 26-week activity heatmap, recent commits, and quick deploy/sync actions.
- **Publish**: Browse unpublished Obsidian notes **or drag-and-drop `.md` + image files**, preview rendered Obsidian Markdown, configure series/subfolder/slug/tags/description, run automated pre-flight checks, and click **Post it 🚀** to move/copy into `posts/` or `projects/`, sync + verify, commit & push, watch CI, and verify HTTP 200 live.
- **Library**: Search, filter, sort all published notes; edit frontmatter in-place, open live, open in Obsidian, toggle draft, or unpublish safely.
- **Deploy & Sync**: Dry-run sync, Sync + Verify, Full Deploy (coordinated with `BlogWatcher.ps1` via `.deploy.lock`), and live watcher Start/Stop/Restart + `watcher.log` tail.
- **Site Health**: Live sitemap crawler + image check + local content integrity score (0–100).
- **Studio**: New note from Obsidian template, Tag rename/merge manager, Series weight planner, Image audit & unused orphan cleaner, and 1-click ATS CV & SetChain Research Paper builders.
- **Settings**: Vault, site URL, repo slug, and Edge path persisted in `dashboard/config.json`.
