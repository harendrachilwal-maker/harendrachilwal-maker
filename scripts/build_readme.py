#!/usr/bin/env python3
"""Write the profile README (README.md) and the contribution squares (rows/).

The README is plain markdown text, so every word can be selected and copied. Only two things are pictures: the name
banner (banner/, drawn once by build_banner.py) and the year of contribution squares (a graph can't be text).

Order: banner, role and intro, Activity, Projects, Writing, Elsewhere. A part with nothing to show is left out.

Read on every run:
- GitHub: the public repos (which show, most recently pushed first, and their stars) and the contribution calendar.
- profile.json: the name, role, intro, each project's title, emoji, group and line, and the Writing and Elsewhere links.

Everything is read before anything is written. If GitHub can't be read, or gives nothing, the run stops there and
the files stay as they were.

    python3 scripts/build_readme.py            the README as GitHub shows it (pictures linked from the main branch)
    python3 scripts/build_readme.py --local    pictures linked from this folder, to look at before a push
"""

import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
config = json.load(open(os.path.join(ROOT, "profile.json"), encoding="utf-8"))
USER = config["user"]
# GitHub keeps a copy of each picture for a few minutes, so a new squares picture gets a new file name (a tag made
# from its content): the README then points at an address GitHub has never served, and the new picture shows at once.
PICTURES = "" if "--local" in sys.argv else f"https://github.com/{USER}/{USER}/raw/main/"
PHONE_UPTO = 767  # px of screen width; below this the banner is the two-line phone picture
WIDTH = 820  # px; GitHub's README column on a laptop. GitHub scales pictures down on narrower screens.

# GitHub's own five shades for a day, none to most, in its light and dark themes.
SHADES = {
    "light": {"days": ["#eff2f5", "#aceebb", "#4ac26b", "#2da44e", "#116329"], "edge": "#1f23280d"},
    "dark": {"days": ["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"], "edge": "#0104090d"},
}


def stop(why):
    print(f"::error::{why}. Nothing was changed.")
    sys.exit(1)


def fetch(url, api=False):
    headers = {"User-Agent": "profile-readme"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as reply:
            return reply.read().decode("utf-8")
    except OSError as problem:  # no network, a timeout, or GitHub answering with an error
        stop(f"Couldn't read {url} ({problem})")


# ---------- reading ----------
def contribution_days():
    """{date: (count, shade 0-4)} for the last year, as the public profile's calendar shows it."""
    page = fetch(f"https://github.com/users/{USER}/contributions")
    said = dict(re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', page))
    days = {}
    for cell in re.findall(r"<td\b[^>]*\bdata-date=[^>]*>", page):
        field = dict(re.findall(r'([\w-]+)="([^"]*)"', cell))
        count = re.match(r"([\d,]+) contribution", said.get(field.get("id"), ""))
        days[field["data-date"]] = (int(count.group(1).replace(",", "")) if count else 0,
                                    min(4, int(field.get("data-level") or 0)))
    if len(days) < 360:
        stop(f"GitHub's contribution calendar for {USER} listed {len(days)} days, not a year")
    # If GitHub changes its page, every day could quietly read as 0. The page also states the year's total, so
    # compare: a small gap is GitHub's own (its total and its squares can differ by a few); a large one stops the run.
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    if not total:
        stop("GitHub's contribution calendar no longer states the year's total")
    stated, added = int(total.group(1).replace(",", "")), sum(count for count, _ in days.values())
    if abs(stated - added) > max(10, stated // 100):
        stop(f"The calendar's days add up to {added:,} but GitHub says {stated:,}")
    return days


def first_sentence(text):
    text = " ".join((text or "").split())
    return re.split(r"(?<=[.!?])\s+", text)[0].rstrip(". ") if text else ""


def shown_projects():
    """[(repo, title, emoji, group, line, stars)]: every public repo of one's own, most recently pushed first."""
    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed", api=True))
    out = []
    for repo in repos:
        name = repo["name"]
        if repo["private"] or repo["fork"] or repo["archived"] or name in config["skip"]:
            continue
        known = config["projects"].get(name, {})
        line = known.get("line") or first_sentence(repo.get("description"))
        if not line:
            print(f"::warning::{name} has no line in profile.json and no GitHub description, so it isn't shown")
            continue
        out.append((name, known.get("title", name), known.get("emoji", config["new_project_emoji"]),
                    known.get("group", config["groups"][-1]), line, repo["stargazers_count"]))
    if not out:
        stop("GitHub listed no public project to show")
    return out


days = contribution_days()
projects = shown_projects()
total = sum(count for count, _ in days.values())


# ---------- the squares ----------
def squares(theme):
    """The year as GitHub draws it: a column a week, Sunday at the top, no labels."""
    shade = SHADES[theme]
    first = dt.date.fromisoformat(min(days))
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)  # back to that week's Sunday
    placed = [((dt.date.fromisoformat(date) - first).days, level) for date, (_, level) in sorted(days.items())]
    weeks = placed[-1][0] // 7 + 1
    pitch = WIDTH / weeks  # from one square's left edge to the next one's
    side = pitch * 0.82 - 1
    height = round(6 * pitch + side + 1, 2)
    rects = "".join(
        f'<rect x="{n // 7 * pitch + .5:.2f}" y="{n % 7 * pitch + .5:.2f}" width="{side:.2f}" height="{side:.2f}" '
        f'rx="2" fill="{shade["days"][level]}" stroke="{shade["edge"]}"/>' for n, level in placed)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height:g}" '
            f'viewBox="0 0 {WIDTH} {height:g}">{rects}</svg>')


# ---------- markdown ----------
def plain(text):
    """Text that markdown shows as written: its own marks (brackets, stars, underscores, tags) kept literal."""
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", text)


def link(text, href, hover, bold=False):
    label = f"**{plain(text)}**" if bold else plain(text)
    return f'[{label}]({href} "{hover.replace(chr(34), chr(39))}")'


def site_name(href):
    return (urllib.parse.urlparse(href).hostname or href).removeprefix("www.")


def picture(alt, light, dark=None, phone=None):
    sources = ""
    if phone:
        sources += f'<source media="(max-width: {PHONE_UPTO}px)" srcset="{PICTURES}{phone}">'
    if dark:
        sources += f'<source media="(prefers-color-scheme: dark)" srcset="{PICTURES}{dark}">'
    return f'<picture>{sources}<img alt="{html.escape(alt, quote=True)}" src="{PICTURES}{light}"></picture>'


# ---------- writing (nothing above this line changes a file) ----------
rows = os.path.join(ROOT, "rows")
os.makedirs(rows, exist_ok=True)
for old in os.listdir(rows):
    if old.endswith(".svg"):
        os.remove(os.path.join(rows, old))
square_file = {}
for theme in SHADES:
    drawing = squares(theme)
    square_file[theme] = f"rows/squares-{theme}-{hashlib.sha1(drawing.encode()).hexdigest()[:8]}.svg"
    with open(os.path.join(ROOT, square_file[theme]), "w", encoding="utf-8") as f:
        f.write(drawing)

md = ["<!-- Written by scripts/build_readme.py. Edit profile.json or the script, not this file. -->", "",
      picture(config["name"], "banner/desk.svg", phone="banner/phone.svg"), ""]

if config["role"]:
    md += [f"**{plain(config['role'])}**", ""]
if config["intro"]:
    md += ["  \n".join(plain(line) for line in config["intro"]), ""]  # two spaces: a line break, not a new paragraph

md += ["## Activity", "",
       f"{total:,} contribution{'' if total == 1 else 's'} in the last year.", "",
       picture("Contribution squares for the last year", square_file["light"], dark=square_file["dark"]), ""]

md += ["## Projects", ""]
for group in config["groups"]:
    members = [p for p in projects if p[3] == group]
    if not members:
        continue
    md += [f"### {plain(group)}", ""]
    for repo, title, emoji, _, line, stars in members:
        count = f" ({stars:,} stars)" if stars >= config["stars_from"] else ""
        name = link(title, f"https://github.com/{USER}/{repo}", f"Open {title} on GitHub", bold=True)
        md.append(f"- {emoji} {name}{count} - {plain(line)}")
    md.append("")

if config["writing"]:
    md += ["## Writing", ""]
    md += [f"- {link(w['title'], w['href'], 'Read on ' + site_name(w['href']))}" for w in config["writing"]]
    md.append("")

if config["elsewhere"]:
    md += ["## Elsewhere", ""]
    md += [f"- {plain(e['label'])}: {link(e['text'], e['href'], 'Open on ' + e['label'])}" for e in config["elsewhere"]]
    md.append("")

path = os.path.join(ROOT, "README.md")
with open(path + ".tmp", "w", encoding="utf-8") as f:
    f.write("\n".join(md).rstrip("\n") + "\n")
os.replace(path + ".tmp", path)
print(f"{total:,} contributions, {len(projects)} projects")
