#!/usr/bin/env python3
r"""
sync_obsidian.py
Unified, strictly one-way, non-destructive Obsidian -> Hugo sync engine.

Reads from:
  <vault>/posts/**     -> <site>/content/posts/**
  <vault>/projects/**  -> <site>/content/projects/**

Copies referenced images to:
  <site>/static/images/<section>/<subpath>/<post-slug>/<slugified-filename>.<ext>

Never modifies any file inside <vault>.
"""

import argparse
import html
import os
import re
import shutil
import sys
from datetime import date as datemod
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tiff", ".tif"}

RE_DOUBLE_FM = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n[ \t]*\r?\n?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)",
    re.DOTALL,
)
RE_SINGLE_FM = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)", re.DOTALL)

RE_FENCE = re.compile(r"(^```[^\n]*\n[\s\S]*?^```|^~~~[^\n]*\n[\s\S]*?^~~~)", re.MULTILINE)
RE_INLINE_CODE = re.compile(r"`[^`\n]+`")

RE_OBS_IMG = re.compile(
    r"!\[\[([^\]|]+\.(?:png|jpg|jpeg|gif|webp|svg|bmp|tiff|tif))(?:\|([^\]]+))?\]\]",
    re.IGNORECASE,
)
RE_MD_IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)", re.IGNORECASE)
RE_WIKILINK = re.compile(r"(?<!!)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")
RE_COMMENT = re.compile(r"%%[\s\S]*?%%")

COLOR_HIGHLIGHT_MAP = {
    "🔴": "red",
    "🟠": "orange",
    "🟡": "yellow",
    "🟢": "green",
    "🔵": "blue",
    "🟣": "purple",
    "🟥": "red",
    "🟧": "orange",
    "🟨": "yellow",
    "🟩": "green",
    "🟦": "blue",
    "🟪": "purple",
}
RE_HIGHLIGHT = re.compile(r"==([^=\n]+?)==")

CALLOUT_ALIASES = {
    "note": ("note", "Note"),
    "abstract": ("abstract", "Abstract"),
    "summary": ("abstract", "Summary"),
    "tldr": ("abstract", "TL;DR"),
    "info": ("info", "Info"),
    "todo": ("todo", "To-Do"),
    "tip": ("tip", "Tip"),
    "hint": ("tip", "Hint"),
    "important": ("tip", "Important"),
    "success": ("success", "Success"),
    "check": ("success", "Check"),
    "done": ("success", "Done"),
    "question": ("question", "Question"),
    "help": ("question", "Help"),
    "faq": ("question", "FAQ"),
    "warning": ("warning", "Warning"),
    "caution": ("warning", "Caution"),
    "attention": ("warning", "Attention"),
    "failure": ("failure", "Failure"),
    "fail": ("failure", "Fail"),
    "missing": ("failure", "Missing"),
    "danger": ("danger", "Danger"),
    "error": ("danger", "Error"),
    "bug": ("bug", "Bug"),
    "example": ("example", "Example"),
    "quote": ("quote", "Quote"),
    "cite": ("quote", "Cite"),
}

CALLOUT_ICONS = {
    "note": "📝",
    "abstract": "📋",
    "info": "ℹ️",
    "todo": "☑️",
    "tip": "💡",
    "success": "✅",
    "question": "❓",
    "warning": "⚠️",
    "failure": "❌",
    "danger": "🚨",
    "bug": "🐛",
    "example": "🧪",
    "quote": "💬",
}

RE_CALLOUT_START = re.compile(r"^>\s*\[!([A-Za-z0-9_-]+)\]([+-])?(?:\s+(.*))?$")
RE_RATING_LINE = re.compile(
    r"^\*\*Honest rating of today['’]s session:\*\*\s*(.+)$", re.MULTILINE | re.IGNORECASE
)
RE_TAGS_SECTION = re.compile(
    r"(?:\n---\s*)?\n##\s*(?:📌\s*)?Tags\s*\n+(?:(?:#[A-Za-z][A-Za-z0-9_-]*|[ \t])+)\s*\Z",
    re.MULTILINE,
)


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^a-z0-9\-]", "", text)
    text = re.sub(r"-{2,}", "-", text)
    return text.strip("-")


def natural_sort_key(path: Path):
    rel = f"{path.parent.name}/{path.name}"
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", rel)]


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
                data[key] = (
                    [x.strip().strip("\"'") for x in inner.split(",") if x.strip()]
                    if inner
                    else []
                )
            elif raw_val.lower() == "true":
                data[key] = True
            elif raw_val.lower() == "false":
                data[key] = False
            elif re.fullmatch(r"-?\d+", raw_val):
                data[key] = int(raw_val)
            else:
                data[key] = raw_val.strip("\"'")
    return data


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


def format_yaml_scalar(val) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    s = str(val)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if (
        any(ch in s for ch in [":", "#", "[", "]", "{", "}", ",", "&", "*", "!", "|", ">", "'", '"', "%", "@", "`"])
        or s == ""
        or s.strip() != s
        or " " in s
        or "/" in s
    ):
        escaped = s.replace('"', '\\"')
        return f'"{escaped}"'
    return s


def dump_frontmatter(fm: dict) -> str:
    priority = [
        "title",
        "date",
        "slug",
        "aliases",
        "description",
        "draft",
        "series",
        "weight",
        "tags",
        "ShowToc",
        "TocOpen",
    ]
    # Omit Obsidian-only workflow fields from Hugo frontmatter
    skip_keys = {"status", "confidence", "publish", "auto_series"}
    lines = ["---"]
    seen = set()
    for k in priority + [k for k in fm if k not in priority]:
        if k in seen or k in skip_keys or k not in fm:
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


def mask_code(text: str) -> tuple[str, list[str]]:
    tokens: list[str] = []

    def _store(m: re.Match) -> str:
        idx = len(tokens)
        tokens.append(m.group(0))
        return f"\x00CODE_{idx}\x00"

    masked = RE_FENCE.sub(_store, text)
    masked = RE_INLINE_CODE.sub(_store, masked)
    return masked, tokens


def unmask_code(text: str, tokens: list[str]) -> str:
    for idx, tok in enumerate(tokens):
        text = text.replace(f"\x00CODE_{idx}\x00", tok)
    return text


def extract_inline_tags(masked_body: str) -> list[str]:
    clean_text = re.sub(r"https?://\S+", "", masked_body)
    found = re.findall(r"(?<![A-Za-z0-9_/&#])#([A-Za-z][A-Za-z0-9_-]*)", clean_text)
    result = []
    seen = set()
    for t in found:
        if re.fullmatch(r"[0-9a-fA-F]{3,8}", t):
            continue
        if t.lower() not in seen:
            seen.add(t.lower())
            result.append(t)
    return result


def build_image_index(root: Path) -> dict[str, list[Path]]:
    idx: dict[str, list[Path]] = {}
    if not root.is_dir():
        return idx
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
            idx.setdefault(p.name.lower(), []).append(p)
            idx.setdefault(slugify(p.stem) + p.suffix.lower(), []).append(p)
    return idx


def find_image_source(
    ref: str,
    note_dir: Path,
    note_stem: str,
    vault_root: Path,
    vault_img_idx: dict[str, list[Path]],
    static_dir: Path,
    static_img_idx: dict[str, list[Path]],
) -> Path | None:
    ref_clean = ref.strip().lstrip("./")
    # 1. Exact relative to note_dir or vault_root
    for base in (note_dir, vault_root):
        cand = base / ref_clean
        if cand.is_file():
            return cand

    # 2. If ref starts with /images/, check static_dir
    if ref.startswith("/images/"):
        cand = static_dir / ref.lstrip("/")
        if cand.is_file():
            return cand

    basename = os.path.basename(ref_clean)
    # 3. Sibling <PostStem>-images, *-images, attachments, images folders
    sibling_dirs = [
        note_dir / f"{note_stem}-images",
        note_dir / "attachments",
        note_dir / "images",
    ]
    if note_dir.is_dir():
        for entry in note_dir.iterdir():
            if entry.is_dir() and "images" in entry.name.lower() and entry not in sibling_dirs:
                sibling_dirs.append(entry)
    for d in sibling_dirs:
        if d.is_dir():
            cand = d / basename
            if cand.is_file():
                return cand
            slug_b = slugify(Path(basename).stem) + Path(basename).suffix.lower()
            for f in d.iterdir():
                if f.is_file() and (f.name.lower() == basename.lower() or slugify(f.stem) + f.suffix.lower() == slug_b):
                    return f

    # 4. Vault-wide index, then static_images fallback
    slug_key = slugify(Path(basename).stem) + Path(basename).suffix.lower()
    for idx in (vault_img_idx, static_img_idx):
        for key in (basename.lower(), slug_key):
            matches = idx.get(key)
            if matches:
                return matches[0]
    return None


def copy_if_changed(src: Path, dst: Path, dry_run: bool) -> bool:
    if dst.exists():
        s_stat, d_stat = src.stat(), dst.stat()
        if s_stat.st_size == d_stat.st_size and int(s_stat.st_mtime) <= int(d_stat.st_mtime):
            return False
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return True


def parse_obs_image_params(param_str: str | None, default_alt: str) -> tuple[str, int | None]:
    if not param_str:
        return default_alt, None
    parts = [p.strip() for p in param_str.split("|") if p.strip()]
    alt = default_alt
    width: int | None = None
    for p in parts:
        m_dim = re.fullmatch(r"(\d+)(?:x\d+)?", p)
        if m_dim:
            width = int(m_dim.group(1))
        else:
            alt = p
    return alt, width


def convert_callouts(text: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = RE_CALLOUT_START.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue

        raw_type = m.group(1).lower()
        fold = m.group(2)  # '+' or '-' or None
        rest_title = (m.group(3) or "").strip()

        ctype, default_title = CALLOUT_ALIASES.get(raw_type, ("note", raw_type.title()))
        icon = CALLOUT_ICONS.get(ctype, "📝")

        body_lines: list[str] = []
        i += 1
        while i < len(lines) and lines[i].startswith(">"):
            body_lines.append(re.sub(r"^>\s?", "", lines[i], count=1))
            i += 1

        # Handle single-line callouts like `> [!tip] Hint Always avoid...`
        if not body_lines and rest_title:
            m_inline = re.match(r"^(Hint|Note|Tip|Warning|Important|Summary)\s+(.+)$", rest_title, re.IGNORECASE)
            if m_inline:
                title = m_inline.group(1).title()
                body_lines.append(m_inline.group(2))
            else:
                title = default_title
                body_lines.append(rest_title)
        else:
            title = rest_title if rest_title else default_title

        title_esc = html.escape(title)
        body_md = "\n".join(body_lines).strip()

        if fold in ("+", "-"):
            open_attr = " open" if fold == "+" else ""
            out.append(f'<details class="obs-callout obs-callout-{ctype}"{open_attr}>')
            out.append(f'<summary class="obs-callout-title"><span class="obs-callout-icon">{icon}</span>{title_esc}</summary>')
            out.append('<div class="obs-callout-body">\n')
            if body_md:
                out.append(body_md)
            out.append("\n</div></details>")
        else:
            out.append(f'<div class="obs-callout obs-callout-{ctype}">')
            out.append(f'<div class="obs-callout-title"><span class="obs-callout-icon">{icon}</span>{title_esc}</div>')
            out.append('<div class="obs-callout-body">\n')
            if body_md:
                out.append(body_md)
            out.append("\n</div></div>")

    return "\n".join(out)


def convert_highlights(text: str) -> str:
    def _repl(m: re.Match) -> str:
        inner = m.group(1)
        for emoji, color in COLOR_HIGHLIGHT_MAP.items():
            if inner.startswith(emoji):
                cleaned = inner[len(emoji) :].lstrip()
                return f'<mark class="obs-hl obs-hl-{color}">{cleaned}</mark>'
        return f'<mark class="obs-hl">{inner}</mark>'

    return RE_HIGHLIGHT.sub(_repl, text)


def convert_session_rating(text: str) -> str:
    def _repl(m: re.Match) -> str:
        raw = m.group(1)
        m_chk = re.search(r"\[x\]\s*(🔴|🟡|🟢)?\s*(Struggling|Getting it|Solid)", raw, re.IGNORECASE)
        if not m_chk:
            return m.group(0)
        label = m_chk.group(2).title()
        cls_map = {"Solid": "solid", "Getting It": "getting", "Struggling": "struggling"}
        emoji_map = {"Solid": "🟢", "Getting It": "🟡", "Struggling": "🔴"}
        cls = cls_map.get(label, "solid")
        em = m_chk.group(1) or emoji_map.get(label, "🟢")
        return f'<div class="session-rating session-rating--{cls}">Session Confidence: <span>{em} {label}</span></div>'

    return RE_RATING_LINE.sub(_repl, text)


def build_note_url_map(vault_root: Path) -> dict[str, str]:
    """Map note basename (lowercase) -> Hugo RelPermalink for [[wikilink]] resolution."""
    url_map: dict[str, str] = {}
    for section in ("posts", "projects"):
        sec_dir = vault_root / section
        if not sec_dir.is_dir():
            continue
        for md in sec_dir.rglob("*.md"):
            if md.name == "_index.md":
                continue
            raw = md.read_text(encoding="utf-8", errors="replace")
            fm, _ = split_frontmatter(raw)
            if fm.get("draft") is True or fm.get("publish") is False:
                continue
            rel_parts = [slugify(p) for p in md.relative_to(sec_dir).parent.parts if p != "."]
            post_slug = fm.get("slug") or slugify(md.stem)
            url = "/" + "/".join([section, *rel_parts, post_slug]) + "/"
            url_map[md.stem.lower()] = url
    return url_map


def sync_section(
    section: str,
    vault_root: Path,
    site_root: Path,
    vault_img_idx: dict[str, list[Path]],
    static_img_idx: dict[str, list[Path]],
    note_url_map: dict[str, str],
    dry_run: bool,
) -> tuple[int, int, list[str]]:
    src_sec = vault_root / section
    dst_sec = site_root / "content" / section
    static_dir = site_root / "static"
    if not src_sec.is_dir():
        return 0, 0, []

    synced_notes = 0
    copied_images = 0
    warnings: list[str] = []
    expected_dst_mds: set[Path] = set()

    # Collect series groups for auto-series/weight
    series_groups: dict[str, list[Path]] = {}
    all_mds = sorted(src_sec.rglob("*.md"))
    for md in all_mds:
        if md.name == "_index.md":
            continue
        rel = md.relative_to(src_sec)
        if len(rel.parts) > 1:
            series_groups.setdefault(rel.parts[0], []).append(md)

    weight_lookup: dict[Path, tuple[str, int]] = {}
    for folder_name, paths in series_groups.items():
        paths.sort(key=natural_sort_key)
        for idx, p in enumerate(paths, start=1):
            weight_lookup[p] = (folder_name, idx)

    # Copy/create _index.md files
    for md in all_mds:
        if md.name != "_index.md":
            continue
        rel = md.relative_to(src_sec)
        dst_md = dst_sec / rel
        expected_dst_mds.add(dst_md.resolve())
        if not dry_run:
            dst_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(md, dst_md)

    # Auto-create _index.md for series folders if missing
    for folder_name in series_groups:
        dst_idx = dst_sec / folder_name / "_index.md"
        expected_dst_mds.add(dst_idx.resolve())
        if not dst_idx.exists() and not dry_run:
            dst_idx.parent.mkdir(parents=True, exist_ok=True)
            dst_idx.write_text(
                f'---\ntitle: "{folder_name}"\ndescription: "{folder_name} study notes and resources."\n---\n',
                encoding="utf-8",
                newline="\n",
            )

    for src_md in all_mds:
        if src_md.name == "_index.md":
            continue
        rel = src_md.relative_to(src_sec)
        # Preserve lowercase ejpt directory in content/posts for clean URLs
        parts = list(rel.parts)
        if section == "posts" and parts and parts[0].lower() == "ejpt":
            parts[0] = "ejpt"
        dst_md = dst_sec.joinpath(*parts)
        expected_dst_mds.add(dst_md.resolve())

        raw = src_md.read_text(encoding="utf-8", errors="replace")
        fm, body = split_frontmatter(raw)

        post_slug = fm.get("slug") or slugify(src_md.stem)
        fm.setdefault("title", src_md.stem.replace("-", " ").strip())
        fm.setdefault("date", datemod.today().isoformat())
        fm["slug"] = post_slug
        if fm.get("publish") is False:
            fm["draft"] = True
        fm.setdefault("draft", False)
        fm.setdefault("ShowToc", True)

        if src_md in weight_lookup and fm.get("auto_series") is not False:
            series_name, weight_num = weight_lookup[src_md]
            fm.setdefault("series", [series_name])
            if not fm.get("series"):
                fm["series"] = [series_name]
            fm["weight"] = int(weight_num)

        # Compute static/images destination directory
        sub_parts = [slugify(p) for p in rel.parent.parts if p != "."]
        if section == "projects":
            img_url_prefix = "/".join(["projects", *sub_parts, post_slug])
        else:
            img_url_prefix = "/".join([*sub_parts, post_slug]) if sub_parts else post_slug
        dst_img_dir = static_dir / "images" / Path(*img_url_prefix.split("/"))

        # Convert session rating before masking inline code (since checkboxes are wrapped in backticks)
        body = convert_session_rating(body)

        # Mask code before body transformations
        masked, code_tokens = mask_code(body)
        masked = RE_COMMENT.sub("", masked)

        # Extract inline #tags and merge into frontmatter
        inline_tags = extract_inline_tags(masked)
        existing_tags = fm.get("tags") or []
        if isinstance(existing_tags, str):
            existing_tags = [existing_tags]
        existing_lower = {t.lower() for t in existing_tags}
        for t in inline_tags:
            if t.lower() not in existing_lower:
                existing_tags.append(t)
                existing_lower.add(t.lower())
        if existing_tags:
            fm["tags"] = existing_tags
        masked = RE_TAGS_SECTION.sub("", masked)

        # Process Obsidian image embeds ![[...]]
        def _repl_obs_img(m: re.Match) -> str:
            nonlocal copied_images
            ref = m.group(1).strip()
            param = m.group(2)
            base = os.path.basename(ref)
            stem, ext = os.path.splitext(base)
            alt, width = parse_obs_image_params(param, stem)
            slug_fname = slugify(stem) + ext.lower()
            src_img = find_image_source(
                ref, src_md.parent, src_md.stem, vault_root, vault_img_idx, static_dir, static_img_idx
            )
            if src_img:
                if copy_if_changed(src_img, dst_img_dir / slug_fname, dry_run):
                    copied_images += 1
            else:
                warnings.append(f"Missing image '{ref}' in {src_md}")
            url = f"/images/{img_url_prefix}/{slug_fname}"
            if width:
                return f'\n\n<figure class="obs-img" style="--img-max-w: {width}px;"><img src="{url}" alt="{html.escape(alt)}" loading="lazy"></figure>\n\n'
            return f"\n\n![{alt}]({url})\n\n"

        masked = RE_OBS_IMG.sub(_repl_obs_img, masked)

        # Process Markdown image links ![alt](path)
        def _repl_md_img(m: re.Match) -> str:
            nonlocal copied_images
            alt = m.group(1)
            target = m.group(2).strip()
            if target.startswith(("http://", "https://", "data:")):
                return m.group(0)
            src_img = find_image_source(
                target, src_md.parent, src_md.stem, vault_root, vault_img_idx, static_dir, static_img_idx
            )
            base = os.path.basename(target.split("?")[0])
            stem, ext = os.path.splitext(base.replace("%20", " "))
            slug_fname = slugify(stem) + ext.lower()
            if src_img:
                if copy_if_changed(src_img, dst_img_dir / slug_fname, dry_run):
                    copied_images += 1
                url = f"/images/{img_url_prefix}/{slug_fname}"
                return f"![{alt or stem}]({url})"
            if target.startswith("/images/"):
                warnings.append(f"Missing static image '{target}' in {src_md}")
            else:
                warnings.append(f"Missing relative image '{target}' in {src_md}")
            return m.group(0)

        masked = RE_MD_IMG.sub(_repl_md_img, masked)

        # Convert [[wikilinks]]
        def _repl_wikilink(m: re.Match) -> str:
            target_note = m.group(1).strip()
            heading = m.group(2)
            display = (m.group(3) or target_note).strip()
            url = note_url_map.get(target_note.lower())
            if url:
                if heading:
                    url = f"{url}#{slugify(heading)}"
                return f"[{display}]({url})"
            return display

        masked = RE_WIKILINK.sub(_repl_wikilink, masked)
        masked = convert_highlights(masked)
        masked = convert_callouts(masked)

        final_body = unmask_code(masked, code_tokens).lstrip("\r\n")
        final_text = dump_frontmatter(fm) + "\n" + final_body
        if not final_text.endswith("\n"):
            final_text += "\n"

        if not dry_run:
            dst_md.parent.mkdir(parents=True, exist_ok=True)
            if not dst_md.exists() or dst_md.read_text(encoding="utf-8", errors="replace") != final_text:
                dst_md.write_text(final_text, encoding="utf-8", newline="\n")
        synced_notes += 1

    # Clean stale .md files in destination that were removed from Obsidian
    if dst_sec.is_dir() and not dry_run:
        for existing in list(dst_sec.rglob("*.md")):
            if existing.resolve() not in expected_dst_mds:
                existing.unlink()
        # Clean empty directories
        for d in sorted([p for p in dst_sec.rglob("*") if p.is_dir()], key=lambda x: len(x.parts), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()

    return synced_notes, copied_images, warnings


def verify_hugo_content(site_root: Path) -> list[str]:
    errors: list[str] = []
    static_dir = site_root / "static"
    for section in ("posts", "projects"):
        sec_dir = site_root / "content" / section
        if not sec_dir.is_dir():
            continue
        for md in sorted(sec_dir.rglob("*.md")):
            raw = md.read_text(encoding="utf-8", errors="replace")
            _, body = split_frontmatter(raw)
            masked, _ = mask_code(body)
            # Check for leaked Obsidian syntax
            if "![" in masked and "[[" in masked and re.search(r"!\[\[[^\]]+\]\]", masked):
                errors.append(f"Leaked Obsidian embed in {md}")
            if re.search(r"(?<!!)\[\[[^\]]+\]\]", masked):
                errors.append(f"Leaked wikilink in {md}")
            if RE_HIGHLIGHT.search(masked):
                errors.append(f"Leaked ==highlight== in {md}")
            # Check all /images/... references exist on disk
            for m in re.finditer(r'(?:!\[[^\]]*\]\(|src=")(/images/[^)"]+)', masked):
                url = m.group(1)
                if not (static_dir / url.lstrip("/")).is_file():
                    errors.append(f"Broken image {url} in {md}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Non-destructive Obsidian -> Hugo sync engine")
    parser.add_argument("--vault", default=r"D:\Obsidian", help="Path to Obsidian vault root")
    parser.add_argument("--site", default=str(Path(__file__).resolve().parent.parent), help="Path to Hugo site root")
    parser.add_argument("--dry-run", action="store_true", help="Simulate sync without writing files")
    parser.add_argument("--verify", action="store_true", help="Verify all links, images, and Obsidian syntax")
    args = parser.parse_args()

    vault_root = Path(args.vault)
    site_root = Path(args.site)

    if not vault_root.is_dir():
        print(f"ERROR: Vault directory not found: {vault_root}")
        return 1

    vault_img_idx = build_image_index(vault_root)
    static_img_idx = build_image_index(site_root / "static" / "images")
    note_url_map = build_note_url_map(vault_root)

    total_notes = 0
    total_imgs = 0
    all_warnings: list[str] = []

    for section in ("posts", "projects"):
        n, c, warns = sync_section(
            section, vault_root, site_root, vault_img_idx, static_img_idx, note_url_map, args.dry_run
        )
        total_notes += n
        total_imgs += c
        all_warnings.extend(warns)

    print(f"Sync complete: {total_notes} notes processed, {total_imgs} image(s) copied.")
    for w in all_warnings:
        print(f"WARN: {w}")

    if args.verify and not args.dry_run:
        errors = verify_hugo_content(site_root)
        if errors or all_warnings:
            for e in errors:
                print(f"VERIFY ERROR: {e}")
            return 1
        print("Verify OK: 0 broken images, 0 leaked Obsidian embeds/wikilinks/highlights.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
