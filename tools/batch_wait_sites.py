"""Batch-study every pthread wait call site and summarise what each function does."""
import json
import os
import subprocess
import sys

# craft-anything CLI：优先环境变量，其次 PATH 里的同名命令
CLI = os.environ.get('CRAFT_CLI', 'craft-anything-cli')
# 仓库根下的 backup/ 与 re/，不写死绝对路径
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SO = os.path.join(ROOT, 'backup', 'libSrc.so.original')
PROJ = os.path.join(ROOT, 're')

SITES = {
    'pthread_join': ['0x13ed984', '0x13ed9f0', '0x13eda50', '0x1507168', '0x1598b8c', '0x15a063c'],
    'pthread_cond_wait': ['0xf6ed18', '0x1506df4', '0x1507388', '0x1531a4c', '0x1531c4c',
                          '0x1573148', '0x157323c', '0x15bde24', '0x15be19c'],
    'pthread_cond_timedwait': ['0x11d4118', '0x1369dd0', '0x13703d0', '0x137052c', '0x1454d5c', '0x1455744'],
}

INTERESTING = ('socket', 'connect', 'send', 'read', 'recv', 'select', 'poll', 'usleep',
               'nanosleep', 'fread', 'fwrite', 'pthread_join', 'pthread_cond_wait',
               'pthread_cond_timedwait', 'pthread_create', 'pthread_exit')


def study(addr):
    try:
        r = subprocess.run(
            [CLI, '--deep', '--allow-run', '--project', PROJ,
             'native-function-study', SO, '--function', addr, '--detail', 'complete'],
            capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not r.stdout.strip():
            return {'error': (r.stderr or 'no output')[:120]}
        d = json.loads(r.stdout)
        res = d.get('result', {})
        return {
            'summary': d.get('summary', ''),
            'callers': [c.get('name') or c.get('caller') for c in res.get('callers', [])],
            'callees': [str(c.get('target')) for c in res.get('callees', [])],
            'names': [c.get('name') for c in res.get('callees', []) if c.get('name')],
            'strings': [s.get('text') for s in (res.get('referenced_strings') or [])][:6],
        }
    except Exception as e:
        return {'error': str(e)[:120]}


for kind, sites in SITES.items():
    print('=' * 70)
    print(kind)
    print('=' * 70)
    for a in sites:
        info = study(a)
        if 'error' in info:
            print(f'{a}: ERROR {info["error"]}')
            continue
        names = [n for n in info['names'] if n]
        interesting = [n for n in names if any(k in n.lower() for k in
                      ('socket', 'connect', 'send', 'read', 'fread', 'poll', 'select'))]
        print(f'{a}  {info["summary"]}')
        if info['callers']:
            print(f'    callers: {info["callers"][:6]}')
        if interesting:
            print(f'    NET-IO callees: {interesting}')
        if info['strings']:
            print(f'    strings: {info["strings"]}')
        print()
