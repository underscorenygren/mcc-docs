#!/bin/bash
# Generate docs-index.json from HTML files in mcc-docs.
# Run after adding/updating docs. Auto-publish picks up the JSON.

set -euo pipefail
cd "$(dirname "$0")"

python3 -c "
import os, json, re, html
from datetime import datetime

docs = []
for f in sorted(os.listdir('.')):
    if not f.endswith('.html'):
        continue
    if f in ('index.html', 'recent.html'):
        continue

    path = f
    mtime = os.path.getmtime(f)
    date = datetime.utcfromtimestamp(mtime).strftime('%Y-%m-%d')

    # Extract title from <title> tag
    title = f.replace('.html', '').replace('-', ' ').title()
    try:
        with open(f, 'r') as fh:
            content = fh.read(2000)
            m = re.search(r'<title>(.*?)</title>', content, re.IGNORECASE)
            if m:
                raw = m.group(1).strip()
                # Strip common suffixes
                for suffix in (' — MCC Docs', ' - MCC Docs', ' | MCC Docs'):
                    if raw.endswith(suffix):
                        raw = raw[:-len(suffix)]
                if raw:
                    title = html.unescape(raw)
    except:
        pass

    # Derive topic from filename pattern
    topic = ''
    prefixes = {
        'session-review': 'session-review',
        'pm-report': 'pm-report',
        'agent-': 'agent',
        'task': 'task',
        'mobile': 'mobile',
        'voice': 'voice',
    }
    for prefix, t in prefixes.items():
        if f.startswith(prefix):
            topic = t
            break

    docs.append({
        'path': path,
        'title': title,
        'date': date,
        'topic': topic,
    })

# Sort by date descending
docs.sort(key=lambda d: d['date'], reverse=True)

# Also scan subdirectories
for subdir in ('message', 'game', 'screenshots'):
    dirpath = subdir
    if not os.path.isdir(dirpath):
        continue
    for f in sorted(os.listdir(dirpath)):
        if not f.endswith('.html'):
            continue
        path = subdir + '/' + f
        mtime = os.path.getmtime(path)
        date = datetime.utcfromtimestamp(mtime).strftime('%Y-%m-%d')
        title = f.replace('.html', '').replace('-', ' ').title()
        try:
            with open(path, 'r') as fh:
                content = fh.read(2000)
                m = re.search(r'<title>(.*?)</title>', content, re.IGNORECASE)
                if m:
                    raw = m.group(1).strip()
                    for suffix in (' — MCC Docs', ' - MCC Docs'):
                        if raw.endswith(suffix):
                            raw = raw[:-len(suffix)]
                    if raw:
                        title = raw
        except:
            pass
        docs.append({
            'path': path,
            'title': title,
            'date': date,
            'topic': subdir,
        })

docs.sort(key=lambda d: d['date'], reverse=True)
print(json.dumps(docs, indent=2))
" > docs-index.json

echo "Generated docs-index.json with $(python3 -c "import json; print(len(json.load(open('docs-index.json'))))" ) entries"
