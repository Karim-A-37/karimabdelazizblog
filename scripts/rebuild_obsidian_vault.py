#!/usr/bin/env python3
r"""
rebuild_obsidian_vault.py
Reconstructs the lost Obsidian vault at D:\Obsidian from the cloned Hugo blog repo
(content/posts, content/projects, static/images) without touching any existing
unrelated folders such as D:\Obsidian\Notes.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

BLOG_ROOT = Path(r"d:\Projects\Blog")
VAULT_ROOT = Path(r"D:\Obsidian")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tiff", ".tif"}

RE_MD_IMG = re.compile(r"!\[([^\]]*)\]\((/images/[^)]+)\)", re.IGNORECASE)
RE_OBS_IMG = re.compile(
    r"!\[\[([^\]|]+\.(?:png|jpg|jpeg|gif|webp|svg|bmp|tiff|tif))(?:\|([^\]]+))?\]\]",
    re.IGNORECASE,
)
RE_DOUBLE_FM = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n[ \t]*\r?\n?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)",
    re.DOTALL,
)
RE_SINGLE_FM = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)", re.DOTALL)
RE_FENCE = re.compile(r"(^```[\s\S]*?^```|^~~~[\s\S]*?^~~~)", re.MULTILINE)
RE_INLINE_CODE = re.compile(r"`[^`\n]+`")


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^a-z0-9\-]", "", text)
    text = re.sub(r"-{2,}", "-", text)
    return text.strip("-")


def build_static_image_index(static_images_dir: Path) -> dict[str, list[Path]]:
    idx: dict[str, list[Path]] = {}
    if not static_images_dir.is_dir():
        return idx
    for p in static_images_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
            idx.setdefault(p.name.lower(), []).append(p)
            slug_key = slugify(p.stem) + p.suffix.lower()
            idx.setdefault(slug_key, []).append(p)
    return idx


def parse_yaml_simple(fm_text: str) -> dict:
    data: dict = {}
    current_key = None
    for raw in fm_text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("#"):
            continue
        m_item = re.match(r"^\s*-\s+(.*)$", line)
        if m_item and current_key:
            val = m_item.group(1).strip().strip("\"'")
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(val)
            continue
        m_kv = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if m_kv:
            key = m_kv.group(1)
            raw_val = m_kv.group(2).strip()
            current_key = key
            if raw_val == "":
                data[key] = []
            elif raw_val.startswith("[") and raw_val.endswith("]"):
                inner = raw_val[1:-1].strip()
                if not inner:
                    data[key] = []
                else:
                    data[key] = [x.strip().strip("\"'") for x in inner.split(",") if x.strip()]
            elif raw_val.lower() == "true":
                data[key] = True
            elif raw_val.lower() == "false":
                data[key] = False
            elif re.fullmatch(r"-?\d+", raw_val):
                data[key] = int(raw_val)
            else:
                data[key] = raw_val.strip("\"'")
    return data


def format_yaml_scalar(val) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    s = str(val)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if any(ch in s for ch in [":", "#", "[", "]", "{", "}", ",", "&", "*", "!", "|", ">", "'", '"', "%", "@", "`"]) or s == "" or s.strip() != s:
        escaped = s.replace('"', '\\"')
        return f'"{escaped}"'
    if " " in s or "/" in s:
        escaped = s.replace('"', '\\"')
        return f'"{escaped}"'
    return s


def dump_frontmatter(fm: dict) -> str:
    order = [
        "title",
        "date",
        "slug",
        "aliases",
        "description",
        "series",
        "weight",
        "tags",
        "status",
        "confidence",
        "draft",
        "ShowToc",
        "TocOpen",
    ]
    lines = ["---"]
    seen = set()
    for k in order + [k for k in fm if k not in order]:
        if k in seen or k not in fm:
            continue
        seen.add(k)
        v = fm[k]
        if v is None:
            continue
        if isinstance(v, list):
            if not v:
                lines.append(f"{k}: []")
            else:
                lines.append(f"{k}:")
                for item in v:
                    lines.append(f"  - {format_yaml_scalar(item)}")
        else:
            lines.append(f"{k}: {format_yaml_scalar(v)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def split_frontmatter(content: str) -> tuple[dict, str]:
    m2 = RE_DOUBLE_FM.match(content)
    if m2:
        d1 = parse_yaml_simple(m2.group(1))
        d2 = parse_yaml_simple(m2.group(2))
        for k, v in d2.items():
            if v and (k not in d1 or not d1[k]):
                d1[k] = v
        return d1, m2.group(3)
    m1 = RE_SINGLE_FM.match(content)
    if m1:
        return parse_yaml_simple(m1.group(1)), m1.group(2)
    return {}, content


def extract_inline_tags(body: str) -> list[str]:
    # Mask code blocks and inline code
    masked = RE_FENCE.sub("", body)
    masked = RE_INLINE_CODE.sub("", masked)
    # Remove URLs
    masked = re.sub(r"https?://\S+", "", masked)
    found = re.findall(r"(?<![A-Za-z0-9_/&#])#([A-Za-z][A-Za-z0-9_-]*)", masked)
    # Filter out obvious CSS hex or single-char false positives
    clean = []
    seen = set()
    for t in found:
        if re.fullmatch(r"[0-9a-fA-F]{3,8}", t):
            continue
        if t.lower() not in seen:
            seen.add(t.lower())
            clean.append(t)
    return clean


def parse_confidence(body: str) -> str | None:
    m = re.search(r"\[x\]\s*(?:🟢|🟡|🔴)?\s*(Solid|Getting it|Struggling)", body, re.IGNORECASE)
    if m:
        return m.group(1).title()
    return None


def resolve_static_image(ref: str, static_dir: Path, img_index: dict[str, list[Path]]) -> Path | None:
    if ref.startswith("/images/"):
        candidate = static_dir / ref.lstrip("/")
        if candidate.is_file():
            return candidate
    basename = os.path.basename(ref)
    for key in (basename.lower(), slugify(Path(basename).stem) + Path(basename).suffix.lower()):
        matches = img_index.get(key)
        if matches:
            return matches[0]
    return None


def process_markdown_note(
    src_md: Path,
    dst_md: Path,
    static_dir: Path,
    img_index: dict[str, list[Path]],
    is_lab3: bool = False,
    rename_day5: bool = False,
) -> tuple[int, list[str]]:
    raw = src_md.read_text(encoding="utf-8", errors="replace")
    fm, body = split_frontmatter(raw)

    # Fix accidental leading "---" rule left right after FM in Day-0
    body_stripped = body.lstrip("\r\n")
    if is_lab3:
        body_stripped = body_stripped.replace("```zed\n", "```text\n").replace("```zed\r\n", "```text\r\n")

    if rename_day5:
        fm["title"] = "Scanning Optimization"
        fm["slug"] = "scanning-optimization"
        aliases = fm.get("aliases") or []
        if "/posts/ejpt/day-5/scanning-optmization/" not in aliases:
            aliases.append("/posts/ejpt/day-5/scanning-optmization/")
        fm["aliases"] = aliases

    # Merge inline #tags into frontmatter tags (preserving existing)
    existing_tags = fm.get("tags") or []
    if isinstance(existing_tags, str):
        existing_tags = [existing_tags]
    existing_lower = {t.lower() for t in existing_tags}
    for t in extract_inline_tags(body_stripped):
        if t.lower() not in existing_lower:
            existing_tags.append(t)
            existing_lower.add(t.lower())
    if existing_tags:
        fm["tags"] = existing_tags

    conf = parse_confidence(body_stripped)
    if conf and "confidence" not in fm:
        fm["confidence"] = conf
    fm.setdefault("status", "Published")
    fm.setdefault("draft", False)
    fm.setdefault("ShowToc", True)

    img_dir = dst_md.parent / f"{dst_md.stem}-images"
    copied = 0
    missing: list[str] = []

    def copy_to_vault(src_img: Path, target_name: str) -> None:
        nonlocal copied
        img_dir.mkdir(parents=True, exist_ok=True)
        dst_img = img_dir / target_name
        if not dst_img.exists() or dst_img.stat().st_size != src_img.stat().st_size:
            shutil.copy2(src_img, dst_img)
            copied += 1

    def repl_md_img(m: re.Match) -> str:
        url = m.group(2)
        src_img = resolve_static_image(url, static_dir, img_index)
        if not src_img:
            missing.append(url)
            return m.group(0)
        fname = os.path.basename(url)
        copy_to_vault(src_img, fname)
        return f"![[{fname}]]"

    def repl_obs_img(m: re.Match) -> str:
        ref = m.group(1)
        param = m.group(2)
        src_img = resolve_static_image(ref, static_dir, img_index)
        if not src_img:
            missing.append(ref)
            return m.group(0)
        fname = os.path.basename(ref)
        copy_to_vault(src_img, fname)
        return f"![[{fname}|{param}]]" if param else f"![[{fname}]]"

    new_body = RE_MD_IMG.sub(repl_md_img, body_stripped)
    new_body = RE_OBS_IMG.sub(repl_obs_img, new_body)

    dst_md.parent.mkdir(parents=True, exist_ok=True)
    dst_md.write_text(dump_frontmatter(fm) + "\n" + new_body.lstrip("\r\n"), encoding="utf-8", newline="\n")
    return copied, missing


def create_support_files() -> None:
    # Templates
    templates_dir = VAULT_ROOT / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)

    (templates_dir / "Blog Post.md").write_text(
        """---
title: "{{title}}"
date: {{date:YYYY-MM-DD}}
slug: ""
description: ""
tags: []
status: Draft
draft: true
ShowToc: true
---

> [!info] Summary
> Brief overview of what this post covers.

## Overview

Write your post here. Paste images directly and embed with `![[image.png]]` or `![[image.png|650]]`.

## Key Takeaways

- Point 1
- Point 2
""",
        encoding="utf-8",
        newline="\n",
    )

    (templates_dir / "Series Note.md").write_text(
        """---
title: "{{title}}"
date: {{date:YYYY-MM-DD}}
slug: ""
series:
  - "eJPT"
weight: 1
tags: []
status: Draft
confidence: Getting It
draft: true
ShowToc: true
---

> [!tip] Learning Objective
> What this session covers and why it matters.

## Core Concepts

### Concept 1

```bash
# Commands here
```

## Summary

1. Key point 1
2. Key point 2

---

**Honest rating of today's session:** `[ ] 🔴 Struggling` | `[x] 🟡 Getting it` | `[ ] 🟢 Solid`
""",
        encoding="utf-8",
        newline="\n",
    )

    (templates_dir / "Project Writeup.md").write_text(
        """---
title: "{{title}}"
date: {{date:YYYY-MM-DD}}
slug: ""
description: ""
series:
  - "wazuh"
weight: 1
tags: []
status: Draft
draft: true
ShowToc: true
---

## Architecture

```mermaid
flowchart LR
    A[Source] --> B[Collector] --> C[Analysis]
```

## Implementation

## Verification & Results

## Key Takeaways
""",
        encoding="utf-8",
        newline="\n",
    )

    # Obsidian Bases dashboard
    (VAULT_ROOT / "Blog Dashboard.base").write_text(
        """filters:
  and:
    - or:
        - file.inFolder("posts")
        - file.inFolder("projects")
    - 'file.ext == "md"'
    - 'file.basename != "_index"'

formulas:
  word_estimate: '(file.size / 5).round(0)'
  publish_state: 'if(draft, "📝 Draft", "✅ Live")'

properties:
  note.title:
    displayName: "Title"
  note.series:
    displayName: "Series"
  note.status:
    displayName: "Status"
  note.confidence:
    displayName: "Confidence"
  note.date:
    displayName: "Date"
  note.weight:
    displayName: "#"
  note.tags:
    displayName: "Tags"
  formula.publish_state:
    displayName: "State"
  formula.word_estimate:
    displayName: "~Words"

views:
  - type: table
    name: "All Posts & Projects"
    sort:
      - property: date
        direction: DESC
    order:
      - file.name
      - series
      - formula.publish_state
      - status
      - confidence
      - date
      - tags
      - formula.word_estimate

  - type: kanban
    name: "Content Pipeline"
    groupBy:
      property: note.status
      direction: ASC
    groupOrder:
      - Idea
      - Draft
      - Review
      - Published
      - null
    order:
      - file.name
      - series
      - date
      - tags

  - type: table
    name: "By Series"
    groupBy:
      property: note.series
      direction: ASC
    sort:
      - property: weight
        direction: ASC
    order:
      - weight
      - file.name
      - formula.publish_state
      - confidence
      - date

  - type: table
    name: "Drafts & In Progress"
    filters:
      or:
        - 'draft == true'
        - 'status != "Published"'
    order:
      - file.name
      - series
      - status
      - date
""",
        encoding="utf-8",
        newline="\n",
    )

    # Home note
    (VAULT_ROOT / "Home.md").write_text(
        """---
title: "Blog Control Center"
---

# Karim's Blog — Obsidian Control Center

![[Blog Dashboard.base]]

## Vault Structure & Publishing Rules

- **Notes / Series**: Put markdown files under `posts/<SeriesName>/...` (for example `posts/eJPT/Day-7/Post Exploitation.md`).
- **Projects**: Put markdown files under `projects/<ProjectName>/...`.
- **Drafts**: Keep `draft: true` in frontmatter until ready to publish.
- **Images**: Paste images into Obsidian (stored in `attachments/` or `<Post>-images/`). Both `![[image.png]]` and `![[image.png|650]]` work automatically.
- **Obsidian Syntax Supported on the Blog**:
  - Callouts: `> [!tip] Title` and foldable `> [!faq]-` / `> [!info]+`
  - Highlights: `==text==` and colored `==🟢text==`
  - Wikilinks: `[[Another Note]]` or `[[Another Note|Label]]`
  - Diagrams & Math: ```` ```mermaid ```` blocks and `$...$` / `$$...$$` LaTeX
  - Inline `#tags`: Automatically merged into Hugo frontmatter `tags`

## Publishing Commands (in `d:\\Projects\\Blog`)

- Preview locally: `.\\Preview-Blog.ps1`
- Publish manually: `.\\Publish-Blog.ps1`
- Enable background auto-publish: `.\\Setup-BlogWatcher.ps1`
""",
        encoding="utf-8",
        newline="\n",
    )

    # Minimal .obsidian/app.json only if not present
    obs_cfg_dir = VAULT_ROOT / ".obsidian"
    app_json = obs_cfg_dir / "app.json"
    if not app_json.exists():
        obs_cfg_dir.mkdir(parents=True, exist_ok=True)
        app_json.write_text(
            json.dumps({"attachmentFolderPath": "./attachments", "useMarkdownLinks": False}, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )


def main() -> int:
    static_dir = BLOG_ROOT / "static"
    img_index = build_static_image_index(static_dir / "images")

    total_notes = 0
    total_images = 0
    all_missing: list[tuple[str, str]] = []

    # 1. Posts
    src_posts = BLOG_ROOT / "content" / "posts"
    dst_posts = VAULT_ROOT / "posts"
    for src_md in sorted(src_posts.rglob("*.md")):
        rel = src_md.relative_to(src_posts)
        parts = list(rel.parts)
        if parts and parts[0].lower() == "ejpt":
            parts[0] = "eJPT"
        rename_day5 = src_md.name == "Scanning Optmization.md"
        if rename_day5:
            parts[-1] = "Scanning Optimization.md"
        dst_md = dst_posts.joinpath(*parts)

        if src_md.name == "_index.md":
            dst_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_md, dst_md)
            continue

        copied, missing = process_markdown_note(
            src_md, dst_md, static_dir, img_index, rename_day5=rename_day5
        )
        total_notes += 1
        total_images += copied
        for m in missing:
            all_missing.append((str(dst_md), m))

    # 2. Projects
    src_projects = BLOG_ROOT / "content" / "projects"
    dst_projects = VAULT_ROOT / "projects"
    for src_md in sorted(src_projects.rglob("*.md")):
        rel = src_md.relative_to(src_projects)
        dst_md = dst_projects / rel
        if src_md.name == "_index.md":
            dst_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_md, dst_md)
            continue
        copied, missing = process_markdown_note(
            src_md,
            dst_md,
            static_dir,
            img_index,
            is_lab3=(src_md.name == "lab-3.md"),
        )
        total_notes += 1
        total_images += copied
        for m in missing:
            all_missing.append((str(dst_md), m))

    create_support_files()

    print(f"Reconstructed {total_notes} notes and copied {total_images} images into {VAULT_ROOT}")
    if all_missing:
        print(f"WARNING: {len(all_missing)} missing image(s):")
        for note, ref in all_missing:
            print(f"  {note} -> {ref}")
        return 1
    print("All image references resolved cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
