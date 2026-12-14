"""Build the site: read site.yaml, papers.yaml and notes/, write to _site/.

    python build.py                          # build
    python -m http.server -d _site 8000      # preview at http://localhost:8000
"""
import collections
DIMS = ("When", "What", "How")
# topic tags shown next to the type badge, independent of When / What / How
TAGS = ("User simulator",)
# application domains (0-2 per paper), shown as quiet badges and a Domain filter
DOMAINS = ("Medical", "Math", "Code", "Data & SQL", "Legal", "Finance", "Robotics", "GUI & Web", "Search",
           "Shopping & Recommendation", "Education", "Games & Puzzles", "Writing")
WHEN_SECTIONS = {
    "4.1": "Detecting Misalignment",
    "4.2": "Choosing an Intervention",
    "4.3": "Learning Intervention Policies",
}
WHAT_SECTIONS = {
    "5.1": "Clarifying Expressed Intent",
    "5.2": "Uncovering Implicit Intent",
    "5.3": "Tracking Evolving Intent",
    "5.4": "Building Mutual Understanding",
}
HOW_SECTIONS = {
    "6.1": "Interacting with the User",
    "6.2": "Retrieving from the Environment",
    "6.3": "Inferring from Context and History",
    "6.4": "Integrating Evidence",
}
NOTE_LANGS = ("zh",)   # extra note languages: notes/<paper>/<user>.<lang>.md
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "_site"
NOTES = ROOT / "notes"
GH_USER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")

# Notes are untrusted input: raw HTML is disabled and javascript: links are rejected.
MD = (
    MarkdownIt("commonmark", {"html": False})
    .enable(["table", "strikethrough"])
    .use(dollarmath_plugin)
)

errors, warnings = [], []


def slugify(pid):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(pid)).strip("-") or "paper"


def load_yaml(name):
    path = ROOT / name
    if not path.exists():
        sys.exit(f"Missing {name}")
    return yaml.safe_load(path.read_text(encoding="utf8")) or {}


def git_dates():
    """Last commit date of each file under notes/ (empty when not in a git repo)."""
    try:
        out = subprocess.run(
            ["git", "-c", "core.quotepath=false", "log", "--format=__%cs", "--name-only", "--", "notes"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    dates, cur = {}, None
    for line in out.splitlines():
        if line.startswith("__"):
            cur = line[2:]
        elif line.strip() and cur:
            dates.setdefault(line.strip(), cur)  # log is newest first; keep the newest
    return dates


def main():
    site = load_yaml("site.yaml")
    papers = load_yaml("papers.yaml") or []
    repo = site.get("repo", "")
    branch = site.get("branch", "main")
    sections = site.get("sections") or []
    sec_by_key = {s["key"]: s for s in sections}
    for s in sections:
        s["owners"] = [o for o in (s.get("owners") or []) if o]
        s.setdefault("color", "gray")
        s.setdefault("code", s["key"][:2])

    by_slug = {}
    for p in papers:
        if not p.get("id") or not p.get("title"):
            errors.append(f"papers.yaml: entry without id or title: {p}")
            continue
        p["slug"] = slugify(p["id"])
        # titles with inline math: "$τ$-Bench" -> "τ-Bench", "$\\neq$" -> "≠"
        t = str(p["title"]).replace("$\\neq$", "≠").replace("$^2$", "²")
        p["title"] = re.sub(r"\$([^$]+)\$", r"\1", t)
        if p["slug"] in by_slug:
            errors.append(f"papers.yaml: duplicate id {p['id']}")
            continue
        if p.get("section") not in sec_by_key:
            warnings.append(f"{p['id']}: section '{p.get('section')}' is not in site.yaml")
        p["notes"] = []
        p["thumb"] = (ROOT / "thumbs" / f"{p['slug']}.webp").exists()
        p["featured"] = None
        # option one: papers are told apart by venue, year and kind (Benchmark / Survey / Paper)
        p["kind"] = p.get("type") if p.get("type") in ("Benchmark", "Survey") else "Paper"
        # Each data/reviews/<paper slug>.yaml records one reviewed classification.
        # Reviews take priority over draft tags, without touching member notes.
        review_file = ROOT / "data" / "reviews" / (p["slug"] + ".yaml")
        p["review"] = None
        p["when_label"] = ""
        if review_file.is_file():
            review = load_yaml(review_file)
            primary = review.get("primary")
            section = str(review.get("section") or "")
            needs_section = primary == "When" and p["kind"] != "Benchmark"
            if (primary not in DIMS or not str(review.get("note") or "").strip()
                    or (section not in WHEN_SECTIONS if needs_section else bool(section))):
                errors.append(f"{review_file.name}: check primary, note and When section")
                continue
            p["review"] = review
            p["dims"] = [primary]
            if section:
                p["when_label"] = WHEN_SECTIONS[section]
        # survey dimensions (docs/classification-rubric.md): zero to two of When / What / How
        bad = [d for d in (p.get("dims") or []) if d not in DIMS]
        if bad:
            errors.append(f"{p['id']}: unknown dims {bad}; use {list(DIMS)}")
        p["dims"] = [d for d in DIMS if d in (p.get("dims") or [])]
        bad = [t for t in (p.get("tags") or []) if t not in TAGS]
        if bad:
            errors.append(f"{p['id']}: unknown tags {bad}; use {list(TAGS)}")
        p["tags"] = [t for t in TAGS if t in (p.get("tags") or [])]
        bad = [d for d in (p.get("domains") or []) if d not in DOMAINS]
        if bad:
            errors.append(f"{p['id']}: unknown domains {bad}; use {list(DOMAINS)}")
        p["domains"] = [d for d in DOMAINS if d in (p.get("domains") or [])]
        # What sub-section (draft): shown only when What is a tag and the paper is not a benchmark
        ws = str(p.get("what_section") or "")
        if ws and ws not in WHAT_SECTIONS:
            errors.append(f"{p['id']}: unknown what_section {ws}; use {list(WHAT_SECTIONS)}")
        p["what_label"] = WHAT_SECTIONS.get(ws, "") if ("What" in p["dims"] and p["kind"] != "Benchmark") else ""
        hs = str(p.get("how_section") or "")
        if hs and hs not in HOW_SECTIONS:
            errors.append(f"{p['id']}: unknown how_section {hs}; use {list(HOW_SECTIONS)}")
        p["how_label"] = HOW_SECTIONS.get(hs, "") if ("How" in p["dims"] and p["kind"] != "Benchmark") else ""
        # workshops the paper was also at, shown next to the conference badge (featured.yaml rule 3)
        ws = p.get("workshops") or []
        p["workshops"] = [str(w) for w in (ws if isinstance(ws, list) else [ws])]
        st = p.get("status") or "preprint"
        p["venue_group"] = (re.sub(r"\s*(?:19|20)\d{2}.*$", "", p.get("venue") or "").strip() or p.get("venue")) if st in ("published", "accepted") \
            else ("Workshop" if st == "workshop" else "arXiv only")
        # arXiv ids are YYMM.NNNNN, so the first-version month is in the id (or the arxiv.org URL)
        m = re.search(r"(?<![\d.])(\d{2})(0[1-9]|1[0-2])\.\d{4,5}", f"{p['id']} {p.get('url') or ''}")
        p["arxiv_label"] = f"arXiv {MONTHS[int(m.group(2)) - 1]} 20{m.group(1)}" if m else f"arXiv {p.get('year') or ''}".strip()
        by_slug[p["slug"]] = p

    # Notes: notes/<paper slug>/<GitHub username>.md, optionally with a Chinese version <username>.zh.md
    dates = git_dates()
    by_note = {}
    for f in sorted(NOTES.glob("*/*.md")) if NOTES.exists() else []:
        if f.name.startswith(("_", ".")) or f.stem.upper() == "README":
            continue
        slug, author = f.parent.name, f.stem
        lang = "en"
        if author.endswith(tuple(f".{l}" for l in NOTE_LANGS)):
            author, lang = author.rsplit(".", 1)
        paper = by_slug.get(slug)
        if not paper:
            warnings.append(f"{f.relative_to(ROOT)}: no paper with id {slug} in papers.yaml, skipped")
            continue
        if not GH_USER.match(author):
            warnings.append(f"{f.relative_to(ROOT)}: file name must be a GitHub username, skipped")
            continue
        text = f.read_text(encoding="utf8").strip()
        # optional front matter: ---\nname: <nickname>\n---
        name = ""
        fm = re.match(r"---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
        if fm:
            try:
                meta = yaml.safe_load(fm.group(1)) or {}
            except yaml.YAMLError:
                meta = {}
                warnings.append(f"{f.relative_to(ROOT)}: front matter is not valid YAML")
            name = str(meta.get("name") or "").strip() if isinstance(meta, dict) else ""
            text = text[fm.end():].strip()
        if not text:
            continue
        rel = f.relative_to(ROOT).as_posix()
        date = dates.get(rel) or dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        n = by_note.get((slug, author))
        if not n:
            n = by_note[(slug, author)] = {"author": author, "name": "", "date": "", "versions": {}}
            paper["notes"].append(n)
        n["versions"][lang] = {"html": MD.render(text), "path": rel}
        n["name"] = n["name"] or name
        n["date"] = max(n["date"], date)
    for n in by_note.values():
        # English first when there is one; the switch on the page lets readers pick
        n["langs"] = [l for l in ("en", *NOTE_LANGS) if l in n["versions"]]
        n["html"], n["path"] = n["versions"][n["langs"][0]]["html"], n["versions"][n["langs"][0]]["path"]
    # one nickname per GitHub user: the one in their most recent note that has one
    nick = {}
    for n in sorted((n for p in by_slug.values() for n in p["notes"] if n["name"]), key=lambda n: n["date"]):
        nick[n["author"]] = n["name"]
    for p in by_slug.values():
        for n in p["notes"]:
            n["name"] = nick.get(n["author"], "")
        p["notes"].sort(key=lambda n: n["date"], reverse=True)
        p["last"] = p["notes"][0]["date"] if p["notes"] else ""

    if errors:
        print("\n".join("Error: " + e for e in errors))
        sys.exit(1)

    # stats
    plist = list(by_slug.values())
    for s in sections:
        mine = [p for p in plist if p.get("section") == s["key"]]
        s["n"] = len(mine)
        s["done"] = sum(1 for p in mine if p["notes"])
    all_notes = [(n, p) for p in plist for n in p["notes"]]
    # featured.yaml: admins' picks, in display order. BaseLoader keeps ids as text (2610.10740 must not become a float).
    picks = []
    fpath = ROOT / "featured.yaml"
    if fpath.exists():
        by_id = {str(p["id"]): p for p in plist}
        for rank, f in enumerate(yaml.load(fpath.read_text(encoding="utf8"), Loader=yaml.BaseLoader) or []):
            fid = (f.get("id") if isinstance(f, dict) else f) or ""
            p = by_id.get(str(fid).strip())
            if not p:
                warnings.append(f"featured.yaml: no paper with id {fid}")
                continue
            p["featured"] = {"why": (f.get("why") or "").strip() if isinstance(f, dict) else "",
                             "by": (f.get("by") or "").strip() if isinstance(f, dict) else "", "rank": rank}
            picks.append(p)
    recent = sorted(all_notes, key=lambda x: x[0]["date"], reverse=True)[:8]
    vstat = collections.Counter(p.get("status") or "preprint" for p in plist)
    stats = {
        "accepted": vstat["published"] + vstat["accepted"], "workshop": vstat["workshop"], "preprint": vstat["preprint"],
        "papers": len(plist),
        "with_notes": sum(1 for p in plist if p["notes"]),
        "notes": len(all_notes),
        "people": len({n["author"] for n, _ in all_notes} | {o for s in sections for o in s["owners"]}),
    }

    gc = site.get("giscus") or {}
    giscus = None
    if gc.get("repo_id") and gc.get("category_id"):
        giscus = {"repo": repo, **gc}

    # "How methods are shifting": share of papers per attribute value, earlier years vs the last two years
    this_year = dt.date.today().year
    recent_ps = [p for p in plist if str(p.get("year") or "").isdigit() and this_year - 1 <= int(p["year"]) <= this_year]
    early_ps = [p for p in plist if str(p.get("year") or "").isdigit() and int(p["year"]) < this_year - 1]
    attr_defs = [
        ("u", "Who plays the user", lambda p: "None" if p.get("user") == "Unspecified" else p.get("user"), ["Human", "User simulator", "Static dataset", "None"]),
        ("tr", "Training", lambda p: p.get("training"), ["RL", "SFT", "Preference optimization", "Training-free", "Not applicable"]),
        ("ty", "Paper type", lambda p: p.get("type"), ["Method", "Benchmark", "Analysis", "User study", "Survey", "Theory / position"]),
        ("ml", "Model", lambda p: p.get("model"), ["LLM", "VLM", "Embodied / VLA", "Speech", "None"]),
    ]
    shift_attrs = []
    for k, name, get, order in attr_defs:
        rows = []
        for v in order:
            a_ = round(100 * sum(get(p) == v for p in early_ps) / max(1, len(early_ps)))
            b_ = round(100 * sum(get(p) == v for p in recent_ps) / max(1, len(recent_ps)))
            if a_ or b_:
                rows.append({"v": v, "a": a_, "b": b_, "d": b_ - a_})
        top = max([max(r["a"], r["b"]) for r in rows] + [10])
        mx = min(100, -(-top // 10) * 10)
        for r in rows:
            r["pa"], r["pb"] = round(100 * r["a"] / mx, 1), round(100 * r["b"] / mx, 1)
        shift_attrs.append({"k": k, "name": name, "rows": rows, "max": mx})
    shift = {"attrs": shift_attrs, "early_label": f"up to {this_year - 2}", "recent_label": f"{this_year - 1}–{str(this_year)[2:]}",
             "n_early": len(early_ps), "n_recent": len(recent_ps)}

    # Topic pages: topics/<slug>.yaml. Their papers are NOT part of the reading list (papers.yaml);
    # papers that are already in it link to their paper page, the rest to arXiv.
    by_id_all = {str(p["id"]): p for p in plist}
    topics = []
    for f in sorted((ROOT / "topics").glob("*.yaml")) if (ROOT / "topics").exists() else []:
        if f.name.startswith(("_", ".")):
            continue
        t = yaml.load(f.read_text(encoding="utf8"), Loader=yaml.BaseLoader) or {}
        t["slug"] = slugify(t.get("slug") or f.stem)
        gkeys = [g["key"] for g in t.get("groups") or []]
        seen = set()
        for q in t.get("papers") or []:
            q["id"] = str(q.get("id") or "").strip()
            if not q["id"] or not q.get("title"):
                errors.append(f"{f.name}: paper without id or title: {q}")
                continue
            if q["id"] in seen:
                warnings.append(f"{f.name}: duplicate id {q['id']}")
            seen.add(q["id"])
            if q.get("group") not in gkeys:
                errors.append(f"{f.name}: {q['id']} has unknown group '{q.get('group')}'")
            q["privileged"] = str(q.get("privileged", "")).lower() == "true"
            main = by_id_all.get(q["id"])
            q["in_list"] = bool(main)
            q["href"] = f"p/{main['slug']}/index.html" if main else f"https://arxiv.org/abs/{q['id']}"
            m = re.search(r"(?<![\d.])(\d{2})(0[1-9]|1[0-2])\.\d{4,5}", q["id"])
            q["arxiv_label"] = f"arXiv {MONTHS[int(m.group(2)) - 1]} 20{m.group(1)}" if m else f"arXiv {q.get('year') or ''}".strip()
        t["papers"] = [q for q in t.get("papers") or [] if q.get("id") and q.get("title")]
        t["by_id"] = {q["id"]: q for q in t["papers"]}
        t["n_in_list"] = sum(q["in_list"] for q in t["papers"])
        for g in t.get("groups") or []:
            g["papers"] = sorted((q for q in t["papers"] if q.get("group") == g["key"]), key=lambda q: q["id"], reverse=True)
        t["groups"] = [g for g in t.get("groups") or [] if g["papers"]]
        topics.append(t)
    if errors:
        print("\n".join("Error: " + e for e in errors))
        sys.exit(1)

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
    common = {"site": site, "repo": repo, "branch": branch, "sections": sections, "sec_by_key": sec_by_key,
              "n_featured": len(picks), "lang_names": {"en": "EN", "zh": "中文"},
              "dim_tips": {"When": "When to step in", "What": "Which part of the intent is missing", "How": "How the gap is resolved"},
              "giscus": giscus, "built": dt.date.today().isoformat(),
              "topics": [{"slug": t["slug"], "nav": t.get("nav") or t.get("title")} for t in topics],
              "v": dt.datetime.now().strftime("%Y%m%d%H%M%S")}

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "p").mkdir(parents=True)
    shutil.copytree(ROOT / "static", OUT / "static")
    (OUT / ".nojekyll").write_text("")
    if (ROOT / "thumbs").exists():
        shutil.copytree(ROOT / "thumbs", OUT / "thumbs")

    index_data = [{
        "slug": p["slug"], "t": p["title"], "y": p.get("year") or "", "v": p.get("venue") or "",
        "s": p.get("section") or "", "ty": p.get("type") or "", "tp": p.get("topic") or "",
        "m": p.get("summary") or "", "a": [n["author"] for n in p["notes"]], "an": [n["name"] for n in p["notes"] if n["name"]], "last": p["last"],
        "al": p.get("also") or [], "u": p.get("user") or "", "tr": p.get("training") or "",
        "mo": p.get("modality") or [], "ml": p.get("model") or "",
        "th": p["thumb"], "f": 1 if p["featured"] else 0, "fr": p["featured"]["rank"] if p["featured"] else 999,
        "st": p.get("status") or "preprint", "va": p["venue_group"], "k": p["kind"], "ax": p["arxiv_label"], "dm": p["dims"],
        "ws": p["workshops"], "wn": p["when_label"], "tg": p["tags"], "do": p["domains"], "wt": p["what_label"], "ht": p["how_label"],
        "rn": (p["review"] or {}).get("note", ""),
    } for p in plist]
    data_json = json.dumps(index_data, ensure_ascii=False).replace("</", "<\\/")
    (OUT / "index.html").write_text(
        env.get_template("index.html").render(
            root="", page="papers", stats=stats, recent=recent, data_json=data_json, picks=picks,
            sec_meta=[{"k": s["key"], "c": s["color"], "code": s["code"], "d": s.get("desc", ""), "o": s["owners"],
                       "n": s["n"], "done": s["done"]} for s in sections], **common),
        encoding="utf8")

    for name, page in (("recommended.html", "featured"),):   # overview.html is retired (kept in templates/)
        (OUT / name).write_text(env.get_template(name).render(root="", page=page, stats=stats, picks=picks, shift=shift, **common),
                                encoding="utf8")

    for t in topics:
        (OUT / f"{t['slug']}.html").write_text(
            env.get_template("topic.html").render(root="", page="topic-" + t["slug"], topic=t, **common), encoding="utf8")

    # the page was called featured.html before; keep old links working
    (OUT / "featured.html").write_text('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=recommended.html"><link rel="canonical" href="recommended.html"><a href="recommended.html">Recommended papers</a>\n')
    tpl = env.get_template("paper.html")
    for p in plist:
        d = OUT / "p" / p["slug"]
        d.mkdir()
        has_math = any('class="math' in v["html"] for n in p["notes"] for v in n["versions"].values())
        (d / "index.html").write_text(
            tpl.render(root="../../", page="paper", paper=p, sec=sec_by_key.get(p.get("section")), has_math=has_math, **common),
            encoding="utf8")

    for w in warnings:
        print("Warning: " + w)
    print(f"Built {stats['papers']} papers, {stats['notes']} notes -> {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
