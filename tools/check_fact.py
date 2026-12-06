"""Validate the fact/ folder: four-field frontmatter + INDEX links resolve."""
import os
import re

BASE = r'<REPO>\fact'
SKIP = {'_TEMPLATE.md', 'README.md', 'INDEX.md'}
REQUIRED = ['summary', 'confidence', 'detail', 'evidence']

files = sorted(f for f in os.listdir(BASE) if f.endswith('.md') and f not in SKIP)
print(f'fact entries: {len(files)}\n')

ok = True
for f in files:
    p = os.path.join(BASE, f)
    text = open(p, encoding='utf-8').read()
    if not text.startswith('---'):
        print(f'[FAIL] {f}: no frontmatter')
        ok = False
        continue
    end = text.index('---', 3)
    fm = text[3:end]
    keys = [m.group(1) for m in re.finditer(r'^([a-z_]+):', fm, re.M)]
    missing = [k for k in REQUIRED if k not in keys]
    conf = re.search(r'^confidence:\s*(\S+)', fm, re.M)
    conf = conf.group(1) if conf else '?'
    prefix = f.split('-')[0]
    status = 'ok' if not missing else 'MISSING ' + ','.join(missing)
    if missing:
        ok = False
    # detail must mention the "failed" part for lesson-style entries
    has_failed = ('试过但不行' in fm) or ('试过但不行' in text)
    print(f'[{status}] {f}  prefix={prefix} confidence={conf} '
          f'detail_has_failed={has_failed} size={len(text)}B')

print('\n--- INDEX links ---')
idx = open(os.path.join(BASE, 'INDEX.md'), encoding='utf-8').read()
links = re.findall(r'\]\(([^)]+\.md)\)', idx)
for link in links:
    exists = os.path.exists(os.path.join(BASE, link))
    print(('[ok]   ' if exists else '[BROKEN] ') + link)
    if not exists:
        ok = False

print('\n--- root AGENTS.md ---')
agents = r'<REPO>\AGENTS.md'
print('exists:', os.path.exists(agents), os.path.getsize(agents), 'bytes' if os.path.exists(agents) else '')

print('\nRESULT:', 'ALL GOOD' if ok else 'ISSUES FOUND')
