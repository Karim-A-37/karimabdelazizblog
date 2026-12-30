# Karim's Blog Control Center (Native Desktop App)

Self-contained native Windows desktop app (powered by a project-local `pywebview` + Windows WebView2 runtime in `dashboard/.venv`) for managing **Karim's Blog** (`https://karimabdelazizblog.tech/`), syncing with **Obsidian (`D:\Obsidian`)**, and deploying via GitHub Actions.

## Launch
- Double-click **`Blog Dashboard.vbs`** in `d:\Projects\Blog\` to open the native desktop window (no browser tabs, no address bar, custom dark titlebar & emerald black-hole icon, instant clean shutdown on close).
- Optional: Run `.\Create-Dashboard-Shortcut.ps1` once to create a **Blog Control Center** Desktop shortcut with the custom app icon.

## Private GitHub Repo Support
- Live CI polling automatically authenticates via `gh auth token` (or an optional `github_token` stored locally in gitignored `dashboard/config.json`) so CI status & Publish waiting work seamlessly even when `Karim-A-37/karimabdelazizblog` is **Private**.

## Pages & Tools
- **Overview**: Live site status, watcher status, GitHub Actions CI status, 26-week activity heatmap, recent commits, and quick Deploy/Sync/Obsidian actions.
- **Publish**: Browse unpublished Obsidian notes **or drag-and-drop `.md` + image files**, preview rendered Obsidian Markdown, configure Section/Series/Subfolder/Slug/Tags/Description, review 7 automated pre-flight checks, and click **Post it 🚀** to publish directly to the blog.
- **Library**: Search, filter, sort all published notes; edit frontmatter in-place, open live, open in Obsidian, toggle draft, or unpublish safely.
- **Deploy & Sync**: Dry-run sync, Sync + Verify, Full Deploy (coordinated with `BlogWatcher.ps1` via `.deploy.lock`), and live watcher Start/Stop/Restart + `watcher.log` tail.
- **Site Health**: Sitemap crawler + image checker + local `verify_hugo_content` integrity score (0–100).
- **Studio**: New note from Obsidian template, Tag rename/merge manager, Series weight planner, Image audit & unused orphan cleaner, and 1-click ATS CV & SetChain Research Paper builders.
- **Settings**: Vault path, live URL, repo slug, Edge fallback path, and optional local GitHub token persisted in gitignored `dashboard/config.json`.
