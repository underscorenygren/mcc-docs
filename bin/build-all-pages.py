#!/usr/bin/env python3
"""Writes the "All pages" index: every served document under a site root, grouped by folder.

Standard library only. The output depends on the files and on git history, never on
the clock, so two runs on the same commit write the same bytes. Any error exits
non-zero, which fails the build that calls it.

  python3 bin/build-all-pages.py --root . --out all/index.html --name "MCC Docs" --skip-noindex
  python3 bin/build-all-pages.py --root site --out site/all/index.html --name "MCC Tasks" \
      --ext .html,.md,.json,.jsonl --src-prefix site --json-viewer reports=reports/render.html?src=

--root          directory that is served as the site root
--out           file to write (inside --root); it is not listed itself
--ext           comma-separated extensions to list (default .html,.pdf)
--skip-noindex  leave out HTML pages that carry <meta name="robots" content="...noindex...">
--skip          comma-separated paths (relative to --root) to leave out; a folder ends with /
--src-prefix    where --root sits in the git repo, when it is not the repo root. A built file
                site/x is dated from the newest commit touching site/x, x, or x with .md for .html
--json-viewer   FOLDER=URL_PREFIX: JSON files in FOLDER that have a "type" open through this viewer

Dates are the last commit that touched the file (UTC). They need full git history
(actions/checkout with fetch-depth: 0); on a shallow clone dates are left blank.
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

SKIP_DIRS = {'node_modules'}
TITLE_SUFFIX = re.compile(r'\s+[—–|-]\s+MCC (Docs|Tasks)$')
META = re.compile(r'<meta\b[^>]*>', re.I)


def read(path):
    with open(path, encoding='utf-8', errors='replace') as fh:
        return fh.read()


def clean(text):
    text = html.unescape(re.sub(r'<[^>]+>', '', text))
    return TITLE_SUFFIX.sub('', ' '.join(text.split()))


def is_noindex(text):
    for tag in META.findall(text):
        if re.search(r'name\s*=\s*["\']?robots', tag, re.I) and re.search(r'noindex', tag, re.I):
            return True
    return False


def json_top(text):
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def title_of(path, text):
    if path.endswith(('.html', '.htm')):
        for pattern in (r'<title[^>]*>(.*?)</title>', r'<h1[^>]*>(.*?)</h1>'):
            m = re.search(pattern, text, re.I | re.S)
            if m and clean(m.group(1)):
                return clean(m.group(1))
    elif path.endswith('.md'):
        m = re.search(r'^#\s+(.+)$', text, re.M)
        if m:
            return clean(m.group(1))
    elif path.endswith('.json'):
        data = json_top(text)
        if isinstance(data.get('title'), str):
            return clean(data['title'])
        # A report without a title: "harvest-2026-12-13b.json" -> "Harvest report 2026-12-13b"
        m = re.search(r'(\d{4}-\d{2}-\d{2}[a-z]?)\.json$', path)
        if m and isinstance(data.get('type'), str):
            return clean(f"{data['type'].capitalize()} report {m.group(1)}")
    return ''


def git_dates(repo_dir):
    """Path (relative to the repo top) -> ISO 8601 UTC time of the newest commit touching it."""
    def git(*args):
        return subprocess.run(('git', '-c', 'core.quotepath=off') + args, cwd=repo_dir, check=True,
                              capture_output=True, text=True).stdout

    if git('rev-parse', '--is-shallow-repository').strip() == 'true':
        print('WARNING: shallow clone, dates left blank (use fetch-depth: 0)', file=sys.stderr)
        return {}, ''
    top = git('rev-parse', '--show-toplevel').strip()
    newest = {}
    stamp = 0
    for line in git('log', '--no-renames', '--name-only', '--pretty=format:@%ct').splitlines():
        if line.startswith('@'):
            stamp = int(line[1:])
        elif line and stamp > newest.get(line, 0):
            newest[line] = stamp
    iso = lambda s: datetime.fromtimestamp(s, timezone.utc).isoformat()
    return {path: iso(s) for path, s in newest.items()}, top


def collect(args):
    root = os.path.abspath(args.root)
    out = os.path.abspath(args.out)
    exts = tuple(e if e.startswith('.') else '.' + e for e in args.ext.split(',') if e)
    skips = [s for s in args.skip.split(',') if s]
    viewers = dict(v.split('=', 1) for v in args.json_viewer)
    dates, top = git_dates(root)
    prefix = args.src_prefix.strip('/')
    pages = []
    hidden = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(('.', '_')) and d not in SKIP_DIRS)
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, '/')
            if name.startswith(('.', '_')) or not name.endswith(exts) or full == out:
                continue
            if any(rel == s or (s.endswith('/') and rel.startswith(s)) for s in skips):
                continue
            text = read(full)
            if args.skip_noindex and name.endswith(('.html', '.htm')) and is_noindex(text):
                hidden += 1
                continue
            folder = os.path.dirname(rel)
            href = rel[:-len('index.html')] if name == 'index.html' else rel
            if name.endswith('.json') and folder in viewers and json_top(text).get('type'):
                href = viewers[folder] + name
            if top:
                in_repo = os.path.relpath(full, top).replace(os.sep, '/')
                candidates = [in_repo]
                if prefix and in_repo.startswith(prefix + '/'):
                    source = in_repo[len(prefix) + 1:]
                    candidates += [source, re.sub(r'\.html$', '.md', source)]
                date = max((dates.get(c, '') for c in candidates), default='')
            else:
                date = ''
            pages.append({
                'folder': folder,
                'name': name,
                'path': rel,
                'href': href or './',
                'title': title_of(name, text) or name,
                'date': date,
            })
    return pages, hidden


def render(args, pages):
    depth = os.path.relpath(os.path.abspath(args.out), os.path.abspath(args.root)).count(os.sep)
    up = '../' * depth
    folders = {}
    for page in pages:
        folders.setdefault(page['folder'], []).append(page)
    parts = []
    for folder in sorted(folders):
        rows = sorted(folders[folder], key=lambda p: (p['name'] != 'index.html', p['name']))
        parts.append(f'<section class="folder"><h2>{html.escape(folder + "/" if folder else "Top level")} '
                     f'<span class="n">{len(rows)}</span></h2>\n<ul class="pages">')
        for p in rows:
            # UTC text to the minute; the script below rewrites it into the reader's timezone.
            utc = p['date'][:16].replace('T', ' ') + ' UTC' if p['date'] else ''
            when = f'<time class="local" datetime="{p["date"]}">{utc}</time>' if p['date'] else ''
            search = html.escape(f"{p['title']} {p['path']} {utc}".lower(), quote=True)
            parts.append(
                f'<li data-s="{search}"><a href="{html.escape(up + p["href"], quote=True)}">{html.escape(p["title"])}</a>'
                f'<span class="path">{html.escape(p["path"])}</span>'
                f'<span class="date">{when}</span></li>')
        parts.append('</ul></section>')
    body = '\n'.join(parts)
    name = html.escape(args.name)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>All pages — {name}</title>
<link rel="stylesheet" href="{up}style.css">
<style>
  #q {{ width: 100%; font: inherit; font-size: 1rem; padding: 0.6rem 0.8rem; margin-bottom: 0.5rem;
       background: var(--surface); color: var(--text); border: 1px solid var(--border); border-radius: 6px; }}
  #q:focus {{ outline: none; border-color: var(--accent); }}
  #count {{ color: var(--text-muted); font-size: 0.8rem; }}
  .folder h2 {{ text-transform: none; letter-spacing: 0; border-bottom: 1px solid var(--border); padding-bottom: 0.3rem; }}
  .folder .n {{ font-weight: 400; font-size: 0.8rem; }}
  .pages {{ list-style: none; padding: 0; }}
  .pages li {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 0.75rem; margin: 0;
              padding: 0.45rem 0; border-bottom: 1px solid var(--border); font-size: 0.92rem; }}
  .pages a {{ flex: 1 1 16rem; min-width: 0; overflow-wrap: anywhere; }}
  .pages .path, .pages .date {{ color: var(--text-muted); font-size: 0.75rem; overflow-wrap: anywhere; }}
  .pages .date {{ margin-left: auto; white-space: nowrap; }}
  [hidden] {{ display: none !important; }}
</style>
</head>
<body>

<nav style="margin-bottom: 1.5rem; font-size: 0.85rem;">
  <a href="{up or './'}">{name}</a>
</nav>

<h1>All pages</h1>
<p class="subtitle">Every page on this site, by folder. Generated on each build; the date and time is the last change in git, shown in your timezone.</p>

<input id="q" type="search" placeholder="Filter by title, path or date" autocomplete="off" aria-label="Filter pages">
<div id="count">{len(pages)} pages</div>

{body}

<script>
(function () {{
  document.querySelectorAll('time.local').forEach(function (t) {{
    var d = new Date(t.getAttribute('datetime'));
    if (isNaN(d)) return;
    t.title = t.textContent;
    t.textContent = d.toLocaleString([], {{ year: 'numeric', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' }});
  }});
  var q = document.getElementById('q');
  var count = document.getElementById('count');
  var total = {len(pages)};
  q.addEventListener('input', function () {{
    var words = q.value.toLowerCase().split(/\\s+/).filter(Boolean);
    var shown = 0;
    document.querySelectorAll('.folder').forEach(function (folder) {{
      var any = false;
      folder.querySelectorAll('li').forEach(function (li) {{
        var s = li.getAttribute('data-s');
        var hit = words.every(function (w) {{ return s.indexOf(w) !== -1; }});
        li.hidden = !hit;
        if (hit) {{ any = true; shown++; }}
      }});
      folder.hidden = !any;
    }});
    count.textContent = words.length ? shown + ' of ' + total + ' pages' : total + ' pages';
  }});
}})();
</script>

</body>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--ext', default='.html,.pdf')
    parser.add_argument('--skip', default='')
    parser.add_argument('--skip-noindex', action='store_true')
    parser.add_argument('--src-prefix', default='')
    parser.add_argument('--json-viewer', action='append', default=[])
    args = parser.parse_args()

    pages, hidden = collect(args)
    if not pages:
        sys.exit(f'ERROR: no pages found under {args.root}')
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        fh.write(render(args, pages))
    folders = len({p['folder'] for p in pages})
    note = f', {hidden} noindex pages left out' if args.skip_noindex else ''
    print(f'Built {args.out}: {len(pages)} pages in {folders} folders{note}')


if __name__ == '__main__':
    main()
