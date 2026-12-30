import argparse, base64, json, os, re, secrets, shutil, socket, subprocess, sys, threading, time, urllib.request, uuid
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent
sys.path.insert(0, str(SITE / "scripts"))
import sync_obsidian as so  # noqa: E402

DEFAULTS = {
    "vault": r"D:\Obsidian",
    "site": str(SITE),
    "live": "https://karimabdelazizblog.tech",
    "repo": "Karim-A-37/karimabdelazizblog",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "github_token": "",
}
CFG_FILE = ROOT / "config.json"
RUNTIME = ROOT / ".runtime.json"
GIT = SITE / ".tools" / "git" / "cmd" / "git.exe"
LOCK = SITE / ".deploy.lock"
WATCHER_LOG = SITE / "watcher.log"
PY = sys.executable.replace("pythonw.exe", "python.exe")
NOFLASH = 0x08000000 if os.name == "nt" else 0
EXCLUDE = {"posts", "projects", "templates", ".obsidian", ".trash"}

TOKEN = secrets.token_urlsafe(24)
PORT = 0
LAST_BEAT = [time.time()]
BEAT_SEEN = [False]
JOBS = {}


def cfg():
    c = dict(DEFAULTS)
    if CFG_FILE.exists():
        try:
            c.update(json.loads(CFG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return c


def vault():
    return Path(cfg()["vault"])


def inside(path, base):
    try:
        Path(path).resolve().relative_to(Path(base).resolve())
        return True
    except Exception:
        return False


def safe_vault_path(rel):
    p = (vault() / rel).resolve()
    if not inside(p, vault()) or ".obsidian" in p.parts:
        raise ValueError("path outside vault")
    return p


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace")


def words(body):
    return len(re.findall(r"\w+", re.sub(r"```[\s\S]*?```", " ", body)))


def iso(v):
    return str(v)[:10] if v else ""


GH_TOKEN_CACHE = [None]


def github_token():
    t = (cfg().get("github_token") or "").strip()
    if t:
        return t
    if GH_TOKEN_CACHE[0] is not None:
        return GH_TOKEN_CACHE[0]
    gh_candidates = [
        r"C:\Users\DELL\.gemini\config\plugins\github\skills\github\scripts\gh.cmd",
        "gh",
    ]
    for gh in gh_candidates:
        if gh != "gh" and not Path(gh).is_file():
            continue
        try:
            r = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, timeout=5, creationflags=NOFLASH)
            if r.returncode == 0 and r.stdout.strip():
                GH_TOKEN_CACHE[0] = r.stdout.strip()
                return GH_TOKEN_CACHE[0]
        except Exception:
            pass
    GH_TOKEN_CACHE[0] = ""
    return ""


def http_json(url, timeout=8):
    headers = {"User-Agent": "BlogDashboard/1.0", "Accept": "application/json"}
    if url.startswith("https://api.github.com/"):
        tok = github_token()
        if tok:
            headers["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def http_status(url, timeout=10):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BlogDashboard/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, int((time.time() - t) * 1000), len(body), body
    except urllib.error.HTTPError as e:
        return e.code, int((time.time() - t) * 1000), 0, b""
    except Exception:
        return 0, int((time.time() - t) * 1000), 0, b""


class Job:
    def __init__(self, title):
        self.id = uuid.uuid4().hex[:10]
        self.title = title
        self.status = "running"
        self.steps = []
        self.log = []
        self.result = None
        JOBS[self.id] = self

    def step(self, label):
        if self.steps and self.steps[-1]["status"] == "running":
            self.steps[-1]["status"] = "ok"
        self.steps.append({"label": label, "status": "running"})
        self.say("== " + label)

    def fail_step(self):
        if self.steps:
            self.steps[-1]["status"] = "error"

    def say(self, line):
        self.log.append(line.rstrip())
        if len(self.log) > 1500:
            del self.log[:300]

    def done(self, ok, result=None):
        if self.steps and self.steps[-1]["status"] == "running":
            self.steps[-1]["status"] = "ok" if ok else "error"
        self.status = "ok" if ok else "error"
        self.result = result

    def view(self):
        return {"id": self.id, "title": self.title, "status": self.status, "steps": self.steps, "log": self.log[-400:], "result": self.result}


def start_job(title, fn):
    job = Job(title)

    def runner():
        try:
            fn(job)
        except Exception as e:
            job.say("ERROR: %s" % e)
            job.fail_step()
            job.done(False, {"error": str(e)})

    threading.Thread(target=runner, daemon=True).start()
    return job


def run(job, cmd, cwd=None, env=None):
    job.say("$ " + " ".join(str(c) for c in cmd))
    p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd or SITE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", creationflags=NOFLASH, env=env)
    for line in p.stdout:
        job.say(line)
    return p.wait()


def git(job, *args):
    return run(job, [GIT, "-c", "http.schannelCheckRevoke=false", *args])


def git_out(*args):
    try:
        r = subprocess.run([str(GIT), "-c", "http.schannelCheckRevoke=false", *args], cwd=str(SITE), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25, creationflags=NOFLASH)
        return r.stdout
    except Exception:
        return ""


def acquire_lock(job):
    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 600:
        raise RuntimeError("Another deploy is running (.deploy.lock is younger than 10 minutes).")
    LOCK.write_text(json.dumps({"pid": os.getpid(), "started": datetime.now().isoformat(), "by": "dashboard"}), encoding="utf-8")


def release_lock():
    try:
        LOCK.unlink()
    except Exception:
        pass


def sync_cmd(dry=False, verify=True):
    c = cfg()
    cmd = [PY, str(SITE / "scripts" / "sync_obsidian.py"), "--vault", c["vault"], "--site", str(SITE)]
    if dry:
        cmd.append("--dry-run")
    elif verify:
        cmd.append("--verify")
    return cmd


def all_notes():
    out = []
    v = vault()
    for section in ("posts", "projects"):
        d = v / section
        if not d.is_dir():
            continue
        for md in sorted(d.rglob("*.md")):
            if md.name == "_index.md":
                continue
            raw = read(md)
            fm, body = so.split_frontmatter(raw)
            rel = md.relative_to(d)
            sub = [so.slugify(p) for p in rel.parent.parts if p != "."]
            slug = fm.get("slug") or so.slugify(md.stem)
            tags = fm.get("tags") or []
            if isinstance(tags, str):
                tags = [tags]
            series = fm.get("series") or ([rel.parts[0]] if len(rel.parts) > 1 else [])
            if isinstance(series, str):
                series = [series]
            w = words(body)
            out.append({
                "path": str(md.relative_to(v)).replace("\\", "/"), "title": fm.get("title") or md.stem, "section": section,
                "series": series, "date": iso(fm.get("date")), "words": w, "min": max(1, round(w / 200)), "tags": tags,
                "images": len(so.RE_OBS_IMG.findall(body)) + len(so.RE_MD_IMG.findall(body)),
                "draft": fm.get("draft") is True or fm.get("publish") is False,
                "weight": int(fm["weight"]) if str(fm.get("weight", "")).isdigit() else 999,
                "description": str(fm.get("description") or ""),
                "url": "/" + "/".join([section, *sub, slug]) + "/",
            })
    return out


def candidates():
    v = vault()
    out = []
    for md in sorted(v.rglob("*.md")):
        rel = md.relative_to(v)
        if rel.parts[0] in EXCLUDE or ".obsidian" in rel.parts:
            continue
        try:
            raw = read(md)
        except Exception:
            continue
        fm, body = so.split_frontmatter(raw)
        out.append({"path": str(rel).replace("\\", "/"), "title": fm.get("title") or md.stem, "words": words(body),
                    "images": len(so.RE_OBS_IMG.findall(body)) + len(so.RE_MD_IMG.findall(body)),
                    "mtime": int(md.stat().st_mtime), "folder": "/".join(rel.parts[:-1])})
    return out


def vault_folders(section):
    d = vault() / section
    res = []
    if d.is_dir():
        for p in sorted(d.iterdir()):
            if p.is_dir():
                subs = sorted(x.name for x in p.iterdir() if x.is_dir())
                res.append({"name": p.name, "subs": subs})
    return res


def preflight(data):
    v = vault()
    src = safe_vault_path(data["path"])
    raw = read(src)
    fm, body = so.split_frontmatter(raw)
    title = (data.get("title") or fm.get("title") or src.stem).strip()
    slug = (data.get("slug") or so.slugify(title)).strip()
    section = data.get("section", "posts")
    folder = (data.get("folder") or "").strip()
    sub = (data.get("sub") or "").strip()
    checks = []

    def chk(label, ok, detail="", level="error"):
        checks.append({"label": label, "ok": bool(ok), "detail": detail, "level": "ok" if ok else level})

    chk("Title present", bool(title))
    chk("Enough content", words(body) >= 50, "%d words" % words(body), "warn")
    dest_dir = v / section / folder / sub if folder else v / section / sub
    dest = dest_dir / (re.sub(r'[\\/:*?"<>|]', "", title) + ".md")
    clash = [n for n in all_notes() if n["section"] == section and n["url"].rstrip("/").endswith("/" + slug) and
             (v / n["path"]).resolve() != dest.resolve() and n["url"].count("/") == (len([x for x in [folder, sub] if x]) + 3)]
    chk("Slug unique in destination", not clash, slug if not clash else "clashes with " + clash[0]["title"])
    chk("Destination free", not dest.exists() or dest.resolve() == src.resolve(), str(dest.relative_to(v)).replace("\\", "/"), "warn")
    static = SITE / "static"
    vimg = so.build_image_index(v)
    simg = so.build_image_index(static / "images")
    missing = []
    for m in so.RE_OBS_IMG.finditer(body):
        ref = m.group(1).strip()
        if not so.find_image_source(ref, src.parent, src.stem, v, vimg, static, simg):
            missing.append(ref)
    for m in so.RE_MD_IMG.finditer(body):
        t = m.group(2).strip()
        if not t.startswith(("http://", "https://", "data:")) and not so.find_image_source(t, src.parent, src.stem, v, vimg, static, simg):
            missing.append(t)
    chk("All images resolvable", not missing, ", ".join(missing[:4]) if missing else "ok")
    urlmap = so.build_note_url_map(v)
    bad = [m.group(1) for m in so.RE_WIKILINK.finditer(body) if m.group(1).strip().lower() not in urlmap]
    chk("Wikilinks resolve", not bad, ("plain text: " + ", ".join(bad[:4])) if bad else "ok", "warn")
    ph = re.findall(r"\{\{[^}]*\}\}|<%[^%]*%>", body)
    chk("No template placeholders", not ph, ph[0] if ph else "ok", "warn")
    final_url = "/" + "/".join([x for x in [section, so.slugify(folder) if folder else "", so.slugify(sub) if sub else "", slug] if x]) + "/"
    return {"checks": checks, "can_post": all(c["ok"] or c["level"] == "warn" for c in checks), "dest": str(dest.relative_to(v)).replace("\\", "/"),
            "url": final_url, "slug": slug, "title": title}


def build_fm(src_fm, data):
    fm = dict(src_fm)
    fm["title"] = data["title"]
    fm["slug"] = data["slug"]
    fm["date"] = data.get("date") or iso(src_fm.get("date")) or date.today().isoformat()
    fm["draft"] = False
    fm.pop("publish", None)
    if data.get("tags"):
        fm["tags"] = data["tags"]
    if data.get("description"):
        fm["description"] = data["description"]
    fm["ShowToc"] = bool(data.get("toc", True))
    return fm


def job_publish(data, dry):
    def fn(job):
        pf = preflight(data)
        v = vault()
        src = safe_vault_path(data["path"])
        fm, body = so.split_frontmatter(read(src))
        data["title"], data["slug"] = pf["title"], pf["slug"]
        new_fm = build_fm(fm, data)
        text = so.dump_frontmatter(new_fm) + "\n" + body.lstrip("\r\n")
        dest = (v / pf["dest"]).resolve()
        if not inside(dest, v):
            raise RuntimeError("destination outside vault")
        job.step("Pre-flight checks")
        for c in pf["checks"]:
            job.say(("[ok] " if c["ok"] else "[!!] ") + c["label"] + " " + c["detail"])
        if not pf["can_post"]:
            raise RuntimeError("Pre-flight failed; fix the red items.")
        job.step("Write note into vault")
        job.say("destination: " + pf["dest"])
        if dry:
            job.say("--- frontmatter preview ---")
            job.say(so.dump_frontmatter(new_fm))
            job.step("Sync (dry run)")
            run(job, sync_cmd(dry=True))
            job.done(True, {"url": pf["url"], "dry": True, "dest": pf["dest"]})
            return
        if dest.exists() and dest.resolve() != src.resolve() and not data.get("overwrite"):
            raise RuntimeError("Destination already exists. Enable overwrite to replace it.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
        if data.get("mode") == "move" and dest.resolve() != src.resolve():
            src.unlink()
            job.say("moved (original removed)")
        acquire_lock(job)
        try:
            job.step("Sync + verify")
            if run(job, sync_cmd()) != 0:
                raise RuntimeError("sync/verify failed")
            job.step("Commit and push")
            git(job, "add", "-A")
            git(job, "commit", "-m", "Publish: " + pf["title"])
            if git(job, "pull", "--rebase", "--autostash", "origin", "main") != 0:
                raise RuntimeError("pull --rebase failed")
            if git(job, "push", "origin", "main") != 0:
                raise RuntimeError("push failed")
        finally:
            release_lock()
        wait_ci_and_live(job, pf["url"])
        job.done(True, {"url": pf["url"], "live": cfg()["live"].rstrip("/") + pf["url"], "dest": pf["dest"]})
    return fn


def wait_ci_and_live(job, url):
    c = cfg()
    job.step("GitHub Actions build")
    t0 = time.time()
    state = "unknown"
    while time.time() - t0 < 240:
        try:
            runs = http_json("https://api.github.com/repos/%s/actions/runs?per_page=1" % c["repo"])["workflow_runs"]
            if runs:
                state = "%s/%s" % (runs[0]["status"], runs[0]["conclusion"])
                job.say("CI: " + state)
                if runs[0]["status"] == "completed":
                    break
        except Exception as e:
            job.say("CI poll failed: %s" % e)
            break
        time.sleep(6)
    job.step("Waiting for live page")
    full = c["live"].rstrip("/") + url
    t0 = time.time()
    while time.time() - t0 < 180:
        code = http_status(full)[0]
        job.say("%s -> %s" % (full, code))
        if code == 200:
            return
        time.sleep(6)
    job.say("Live page not confirmed yet (CDN may still be updating).")


def job_deploy(job):
    acquire_lock(job)
    try:
        job.step("Sync + verify")
        if run(job, sync_cmd()) != 0:
            raise RuntimeError("sync/verify failed")
        job.step("Commit and push")
        git(job, "add", "-A")
        dirty = git_out("status", "--porcelain")
        if dirty.strip():
            git(job, "commit", "-m", "Auto-deploy: " + datetime.now().strftime("%Y-%m-%d %H:%M"))
            if git(job, "pull", "--rebase", "--autostash", "origin", "main") != 0:
                raise RuntimeError("pull --rebase failed")
            if git(job, "push", "origin", "main") != 0:
                raise RuntimeError("push failed")
        else:
            job.say("Nothing to commit.")
    finally:
        release_lock()
    job.done(True, {})


def watcher_procs():
    ps = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*BlogWatcher.ps1*' -and $_.ProcessId -ne $PID } | Select-Object ProcessId | ConvertTo-Json -Compress"
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20, creationflags=NOFLASH)
        s = r.stdout.strip()
        if not s:
            return []
        d = json.loads(s)
        return [x["ProcessId"] for x in (d if isinstance(d, list) else [d])]
    except Exception:
        return []


def overview():
    notes = all_notes()
    v = vault()
    series = {s for n in notes for s in n["series"]}
    tags = {t for n in notes for t in n["tags"]}
    drafts = len(candidates())
    imgs = len(list((SITE / "static" / "images").rglob("*.*"))) if (SITE / "static" / "images").is_dir() else 0
    commits = []
    for line in git_out("log", "-12", "--pretty=%h|%s|%ct").splitlines():
        p = line.split("|", 2)
        if len(p) == 3:
            commits.append({"hash": p[0], "msg": p[1], "ts": int(p[2])})
    heat = {}
    for n in notes:
        if n["date"]:
            heat[n["date"]] = heat.get(n["date"], 0) + 1
    for line in git_out("log", "-400", "--pretty=%cs").splitlines():
        heat[line.strip()] = heat.get(line.strip(), 0) + 1
    return {"notes": len([n for n in notes if n["section"] == "posts"]), "projects": len([n for n in notes if n["section"] == "projects"]),
            "words": sum(n["words"] for n in notes), "minutes": sum(n["min"] for n in notes), "series": len(series), "tags": len(tags),
            "images": imgs, "unpublished": drafts, "commits": commits, "heat": heat, "vault": str(v)}


def live_status():
    c = cfg()
    code, ms, size, _ = http_status(c["live"] + "/")
    ci = None
    try:
        runs = http_json("https://api.github.com/repos/%s/actions/runs?per_page=5" % c["repo"])["workflow_runs"]
        ci = [{"status": r["status"], "conclusion": r["conclusion"], "title": r["head_commit"]["message"].splitlines()[0][:70] if r.get("head_commit") else "",
               "created": r["created_at"], "url": r["html_url"]} for r in runs]
    except Exception:
        pass
    return {"code": code, "ms": ms, "ci": ci, "watcher": bool(watcher_procs()), "lock": LOCK.exists()}


def job_health(job):
    c = cfg()
    base = c["live"].rstrip("/")
    job.step("Fetch sitemap")
    code, ms, size, body = http_status(base + "/sitemap.xml")
    if code != 200:
        raise RuntimeError("sitemap.xml returned %s" % code)
    urls = re.findall(r"<loc>([^<]+)</loc>", body.decode("utf-8", "replace"))
    job.say("%d URLs" % len(urls))
    job.step("Check pages")
    pages, bad, assets = [], [], set()
    lock = threading.Lock()

    def chk(u):
        s, m, sz, b = http_status(u)
        with lock:
            pages.append({"url": u, "code": s, "ms": m, "size": sz})
            if s != 200:
                bad.append(u + " -> %s" % s)
            if s == 200 and b:
                t = b.decode("utf-8", "replace")
                for r in re.findall(r'<img[^>]+src="([^"]+)"', t):
                    if r.startswith("/"):
                        assets.add(base + r)
                    elif r.startswith(base):
                        assets.add(r)

    ths = []
    for u in urls:
        t = threading.Thread(target=chk, args=(u,))
        ths.append(t)
        t.start()
        while sum(x.is_alive() for x in ths) >= 6:
            time.sleep(0.05)
    for t in ths:
        t.join()
    job.step("Check images")
    ibad = []
    for a in sorted(assets):
        s = http_status(a)[0]
        if s != 200:
            ibad.append(a + " -> %s" % s)
    job.step("Local content audit")
    notes = all_notes()
    issues = []
    for n in notes:
        if len(n["title"]) > 60:
            issues.append("Long title (%d): %s" % (len(n["title"]), n["title"]))
        if not n["tags"]:
            issues.append("No tags: " + n["title"])
    for e in so.verify_hugo_content(SITE):
        issues.append(e)
    big = []
    img_dir = SITE / "static" / "images"
    if img_dir.is_dir():
        for p in img_dir.rglob("*.*"):
            if p.stat().st_size > 400 * 1024:
                big.append({"file": str(p.relative_to(SITE / "static")).replace("\\", "/"), "kb": p.stat().st_size // 1024})
    big.sort(key=lambda x: -x["kb"])
    score = max(0, 100 - 8 * len(bad) - 4 * len(ibad) - min(20, len(issues)) - min(15, len(big)))
    slow = sorted(pages, key=lambda x: -x["ms"])[:5]
    job.done(True, {"score": score, "pages": len(pages), "bad": bad, "bad_images": ibad, "issues": issues, "big_images": big[:30], "slowest": slow})


def tag_counts():
    v = vault()
    counts = {}
    for md in v.rglob("*.md"):
        rel = md.relative_to(v)
        if ".obsidian" in rel.parts or ".trash" in rel.parts:
            continue
        try:
            fm, _ = so.split_frontmatter(read(md))
        except Exception:
            continue
        tags = fm.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        for t in tags:
            counts[str(t)] = counts.get(str(t), 0) + 1
    return counts


def rename_tag(old, new, apply):
    v = vault()
    hits = []
    for md in v.rglob("*.md"):
        rel = md.relative_to(v)
        if ".obsidian" in rel.parts or ".trash" in rel.parts:
            continue
        raw = read(md)
        fm, body = so.split_frontmatter(raw)
        tags = fm.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        if old in tags:
            hits.append(str(rel).replace("\\", "/"))
            if apply:
                out = []
                for t in tags:
                    t = new if t == old else t
                    if t not in out:
                        out.append(t)
                fm["tags"] = out
                md.write_text(so.dump_frontmatter(fm) + "\n" + body.lstrip("\r\n"), encoding="utf-8", newline="\n")
    return hits


def toggle_draft(rel):
    p = safe_vault_path(rel)
    fm, body = so.split_frontmatter(read(p))
    if fm.get("publish") is False or fm.get("draft") is True:
        fm.pop("publish", None)
        fm["draft"] = False
        state = "live"
    else:
        fm["publish"] = False
        state = "draft"
    p.write_text(so.dump_frontmatter(fm) + "\n" + body.lstrip("\r\n"), encoding="utf-8", newline="\n")
    return state


def unpublish(rel):
    p = safe_vault_path(rel)
    dst = vault() / "Notes" / "_Unpublished" / p.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dst))
    return str(dst.relative_to(vault())).replace("\\", "/")


def new_note(data):
    v = vault()
    tpl = safe_vault_path("templates/" + data["template"])
    title = re.sub(r'[\\/:*?"<>|]', "", data["title"]).strip()
    if not title:
        raise ValueError("title required")
    folder = safe_vault_path(data.get("folder") or "Notes")
    dest = folder / (title + ".md")
    if dest.exists():
        raise ValueError("note already exists")
    txt = read(tpl).replace("{{title}}", title).replace("{{date}}", date.today().isoformat())
    folder.mkdir(parents=True, exist_ok=True)
    dest.write_text(txt, encoding="utf-8", newline="\n")
    return str(dest.relative_to(v)).replace("\\", "/")


def open_target(what, arg=""):
    c = cfg()
    if what == "obsidian":
        os.startfile("obsidian://open?path=" + urllib.request.quote(str(safe_vault_path(arg))))
    elif what == "vault":
        os.startfile("obsidian://open?path=" + urllib.request.quote(str(vault())))
    elif what == "url":
        if arg.startswith(("https://", "http://")):
            os.startfile(arg)
    elif what == "repo":
        os.startfile(str(SITE))
    elif what == "log":
        os.startfile(str(WATCHER_LOG))


def upload_files(files):
    if not isinstance(files, list) or not files:
        raise ValueError("no files provided")
    dest_dir = vault() / "Notes" / "_Uploads"
    dest_dir.mkdir(parents=True, exist_ok=True)
    uploaded, mds = [], []
    allowed = {".md"} | so.IMAGE_EXTS
    for item in files:
        raw_name = os.path.basename(str(item.get("name") or "")).strip()
        clean = re.sub(r'[\\/:*?"<>|]', "_", raw_name)
        ext = Path(clean).suffix.lower()
        if not clean or ext not in allowed:
            raise ValueError("unsupported file: " + raw_name)
        dst = (dest_dir / clean).resolve()
        if not inside(dst, dest_dir):
            raise ValueError("invalid upload path")
        data = base64.b64decode(item.get("b64") or "")
        if len(data) > 25 * 1024 * 1024:
            raise ValueError("file too large (>25 MB): " + clean)
        dst.write_bytes(data)
        rel = str(dst.relative_to(vault())).replace("\\", "/")
        uploaded.append(rel)
        if ext == ".md":
            mds.append(rel)
    return {"uploaded": uploaded, "md": mds}


def edit_library_note(d):
    p = safe_vault_path(d["path"])
    fm, body = so.split_frontmatter(read(p))
    if d.get("title"):
        fm["title"] = str(d["title"]).strip()
    if d.get("date"):
        fm["date"] = str(d["date"]).strip()[:10]
    if "description" in d:
        desc = str(d["description"]).strip()
        if desc:
            fm["description"] = desc
        else:
            fm.pop("description", None)
    if "tags" in d:
        tags = [str(t).strip() for t in (d["tags"] or []) if str(t).strip()]
        if tags:
            fm["tags"] = tags
        else:
            fm.pop("tags", None)
    if "series" in d:
        ser = [str(s).strip() for s in (d["series"] or []) if str(s).strip()]
        if ser:
            fm["series"] = ser
        else:
            fm.pop("series", None)
    if str(d.get("weight", "")).strip().isdigit():
        fm["weight"] = int(d["weight"])
    p.write_text(so.dump_frontmatter(fm) + "\n" + body.lstrip("\r\n"), encoding="utf-8", newline="\n")
    return {"ok": True}


def series_plan():
    groups = {}
    for n in all_notes():
        for s in n["series"]:
            groups.setdefault(s, []).append(n)
    out = []
    for name in sorted(groups.keys()):
        items = sorted(groups[name], key=lambda x: (x["weight"], x["date"], x["title"]))
        out.append({
            "name": name,
            "words": sum(x["words"] for x in items),
            "minutes": sum(x["min"] for x in items),
            "notes": [{"path": x["path"], "title": x["title"], "weight": x["weight"], "words": x["words"], "date": x["date"]} for x in items],
        })
    return out


def reorder_series(paths):
    if not isinstance(paths, list) or not paths:
        raise ValueError("paths required")
    for idx, rel in enumerate(paths, start=1):
        p = safe_vault_path(rel)
        fm, body = so.split_frontmatter(read(p))
        fm["weight"] = idx
        p.write_text(so.dump_frontmatter(fm) + "\n" + body.lstrip("\r\n"), encoding="utf-8", newline="\n")
    return {"updated": len(paths)}


def images_audit():
    img_dir = SITE / "static" / "images"
    if not img_dir.is_dir():
        return {"count": 0, "total_kb": 0, "heavy": [], "orphans": []}
    corpus_parts = []
    for folder in (SITE / "content", SITE / "layouts", SITE / "scripts"):
        if folder.is_dir():
            for ext in ("*.md", "*.html"):
                for f in folder.rglob(ext):
                    try:
                        corpus_parts.append(read(f))
                    except Exception:
                        pass
    corpus = "\n".join(corpus_parts)
    total, count, heavy, orphans = 0, 0, [], []
    for p in sorted(img_dir.rglob("*.*")):
        if not p.is_file():
            continue
        sz = p.stat().st_size
        total += sz
        count += 1
        rel = "/" + str(p.relative_to(SITE / "static")).replace("\\", "/")
        kb = sz // 1024
        if sz > 400 * 1024:
            heavy.append({"file": rel, "kb": kb})
        if rel not in corpus and urllib.request.quote(rel) not in corpus:
            orphans.append({"file": rel, "kb": kb})
    heavy.sort(key=lambda x: -x["kb"])
    orphans.sort(key=lambda x: -x["kb"])
    return {"count": count, "total_kb": total // 1024, "heavy": heavy[:40], "orphans": orphans[:60]}


def clean_orphan_images(files):
    img_dir = (SITE / "static" / "images").resolve()
    removed = []
    for rel in (files or []):
        p = (SITE / "static" / str(rel).lstrip("/")).resolve()
        if not inside(p, img_dir) or not p.is_file():
            continue
        p.unlink()
        removed.append(rel)
    return {"removed": len(removed)}


def build_doc_job(kind):
    script = "generate_cv.py" if kind == "cv" else "generate_research_paper.py"
    label = "Rebuild 1-Page ATS CV (PDF)" if kind == "cv" else "Rebuild SetChain Research Paper (PDF + DOCX)"
    def fn(job):
        job.step(label)
        rc = run(job, [PY, str(SITE / "scripts" / script)])
        if rc != 0:
            raise RuntimeError(script + " exited with code %d" % rc)
        job.done(True, {"script": script})
    return fn


def watcher_ctl(action):
    pids = watcher_procs()
    if action in ("stop", "restart"):
        for pid in pids:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOFLASH)
        time.sleep(0.5)
    if action in ("start", "restart") and (action == "restart" or not pids):
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(SITE / "BlogWatcher.ps1")],
                         cwd=str(SITE), creationflags=NOFLASH)
        time.sleep(0.8)
    return {"running": bool(watcher_procs())}


def tail_log(n=300):
    if not WATCHER_LOG.exists():
        return []
    try:
        return read(WATCHER_LOG).splitlines()[-n:]
    except Exception:
        return []


MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon"}


class H(BaseHTTPRequestHandler):
    server_version = "BlogDash/1.0"

    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        b = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _host_ok(self):
        h = (self.headers.get("Host") or "").lower()
        return h in ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def route(self, method):
        if not self._host_ok():
            return self._send(403, {"error": "bad host"})
        u = urlparse(self.path)
        path = u.path
        if not path.startswith("/api/"):
            f = (ROOT / "ui" / (path.lstrip("/") or "index.html")).resolve()
            if not inside(f, ROOT / "ui") or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            return self._send(200, f.read_bytes(), MIME.get(f.suffix, "application/octet-stream"))
        if self.headers.get("X-Token") != TOKEN:
            return self._send(403, {"error": "forbidden"})
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            data = self._body() if method == "POST" else {}
            self._send(200, self.api(method, path, q, data))
        except Exception as e:
            self._send(400, {"error": str(e)})

    def api(self, method, path, q, d):
        if path == "/api/heartbeat":
            BEAT_SEEN[0] = True
            LAST_BEAT[0] = time.time()
            return {"ok": True}
        if path == "/api/config":
            if method == "POST":
                CFG_FILE.write_text(json.dumps({**cfg(), **{k: v for k, v in d.items() if k in DEFAULTS}}, indent=2), encoding="utf-8")
            return cfg()
        if path == "/api/overview":
            return overview()
        if path == "/api/live":
            return live_status()
        if path == "/api/candidates":
            return candidates()
        if path == "/api/note":
            p = safe_vault_path(q["path"])
            fm, body = so.split_frontmatter(read(p))
            return {"fm": {k: (v if isinstance(v, (str, int, float, bool, list)) else str(v)) for k, v in fm.items()}, "body": body, "title": fm.get("title") or p.stem}
        if path == "/api/folders":
            return {"folders": vault_folders(q.get("section", "posts")), "tags": sorted(tag_counts().keys())}
        if path == "/api/preflight":
            return preflight(d)
        if path == "/api/publish":
            return {"job": start_job("Publish", job_publish(d, bool(d.get("dry")))).id}
        if path == "/api/upload":
            return upload_files(d.get("files"))
        if path == "/api/library":
            return all_notes()
        if path == "/api/library/edit":
            return edit_library_note(d)
        if path == "/api/library/toggle":
            return {"state": toggle_draft(d["path"])}
        if path == "/api/library/unpublish":
            return {"moved": unpublish(d["path"])}
        if path == "/api/series":
            return series_plan()
        if path == "/api/series/reorder":
            return reorder_series(d.get("paths"))
        if path == "/api/images/audit":
            return images_audit()
        if path == "/api/images/clean":
            return clean_orphan_images(d.get("files"))
        if path == "/api/build-doc":
            kind = d.get("kind")
            if kind not in ("cv", "paper"):
                raise ValueError("kind must be cv or paper")
            return {"job": start_job("Build " + kind, build_doc_job(kind)).id}
        if path == "/api/sync":
            dry = bool(d.get("dry"))
            return {"job": start_job("Sync", lambda j: (j.step("Dry run" if dry else "Sync + verify"), j.done(run(j, sync_cmd(dry=dry)) == 0))).id}
        if path == "/api/deploy":
            return {"job": start_job("Deploy", job_deploy).id}
        if path == "/api/health":
            return {"job": start_job("Site health", job_health).id}
        if path.startswith("/api/jobs/"):
            j = JOBS.get(path.rsplit("/", 1)[1])
            if not j:
                raise ValueError("no such job")
            return j.view()
        if path == "/api/watcher":
            return {"running": bool(watcher_procs()), "lock": LOCK.exists(), "log": tail_log()}
        if path == "/api/watcher/ctl":
            return watcher_ctl(d["action"])
        if path == "/api/tags":
            return tag_counts()
        if path == "/api/tags/rename":
            hits = rename_tag(d["old"], d["new"], bool(d.get("apply")))
            return {"files": hits}
        if path == "/api/templates":
            t = vault() / "templates"
            return sorted(p.name for p in t.glob("*.md")) if t.is_dir() else []
        if path == "/api/newnote":
            return {"path": new_note(d)}
        if path == "/api/open":
            open_target(d["what"], d.get("arg", ""))
            return {"ok": True}
        raise ValueError("unknown endpoint")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def edge(url):
    c = cfg()
    exe = c["edge"]
    if not Path(exe).exists():
        os.startfile(url)
        return
    subprocess.Popen([exe, "--app=" + url, "--user-data-dir=" + str(ROOT / ".edge-profile"), "--window-size=1440,920", "--no-first-run",
                      "--disable-features=Translate"], creationflags=NOFLASH)


def existing_instance():
    if not RUNTIME.exists():
        return None
    try:
        r = json.loads(RUNTIME.read_text(encoding="utf-8"))
        req = urllib.request.Request("http://127.0.0.1:%d/api/heartbeat" % r["port"], headers={"X-Token": r["token"], "Host": "127.0.0.1:%d" % r["port"]})
        urllib.request.urlopen(req, timeout=2).read()
        return r
    except Exception:
        return None


def start_inprocess(port=0):
    global PORT
    PORT = port or free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, PORT, TOKEN


def main():
    global PORT
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    a = ap.parse_args()
    ex = existing_instance()
    if ex and not a.no_browser:
        edge("http://127.0.0.1:%d/?t=%s" % (ex["port"], ex["token"]))
        return
    PORT = a.port or free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    RUNTIME.write_text(json.dumps({"port": PORT, "token": TOKEN}), encoding="utf-8")
    print("token=" + TOKEN, "port=%d" % PORT, flush=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if not a.no_browser:
        edge("http://127.0.0.1:%d/?t=%s" % (PORT, TOKEN))
    started = time.time()
    try:
        while True:
            time.sleep(2)
            if BEAT_SEEN[0] and time.time() - LAST_BEAT[0] > 25:
                break
            if not BEAT_SEEN[0] and not a.no_browser and time.time() - started > 90:
                break
    except KeyboardInterrupt:
        pass
    finally:
        try:
            RUNTIME.unlink()
        except Exception:
            pass
        srv.shutdown()


if __name__ == "__main__":
    main()
