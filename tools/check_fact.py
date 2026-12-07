"""Validate the fact/ folder: four-field frontmatter + INDEX links resolve."""
import os
import re

# 仓库根下的 fact/，不写死绝对路径：脚本放哪都能找到自己旁边那棵树
BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'fact')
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
    # frontmatter 的结束标记必须是独占一行的 ---。detail 里粘进来的日志可能含 ----- 之类的
    # 分隔线，用 index() 找 '---' 会在那里提前截断，把后面的字段误判成缺失
    m = re.search(r'^---\s*$', text[3:], re.M)
    if not m:
        print(f'[FAIL] {f}: frontmatter not closed')
        ok = False
        continue
    fm = text[3:3 + m.start()]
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
agents = os.path.join(os.path.dirname(BASE), 'AGENTS.md')
print('exists:', os.path.exists(agents), os.path.getsize(agents), 'bytes' if os.path.exists(agents) else '')

print('\nRESULT:', 'ALL GOOD' if ok else 'ISSUES FOUND')
