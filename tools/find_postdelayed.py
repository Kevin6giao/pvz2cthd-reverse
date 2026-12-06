"""Find Handler.postDelayed calls with long delays in the smali tree."""
import os
import re

ROOTS = [r'dec175f\smali', r'dec175f\smali_classes2']
hits = []
for root in ROOTS:
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith('.smali'):
                continue
            p = os.path.join(d, f)
            try:
                lines = open(p, encoding='utf-8', errors='replace').read().splitlines()
            except Exception:
                continue
            for i, l in enumerate(lines):
                if 'postDelayed' not in l:
                    continue
                # look for const before/after within 6 lines
                lo, hi = max(0, i - 8), min(len(lines), i + 8)
                consts = []
                for j in range(lo, hi):
                    m = re.match(r'\s*const(/16|/4|/high16)? v\d+, (0x[0-9a-fA-F]+|-?\d+)$', lines[j])
                    if m:
                        try:
                            consts.append(int(m.group(2), 16) if m.group(2).startswith('0x') else int(m.group(2)))
                        except ValueError:
                            pass
                longs = [c for c in consts if c >= 20000]
                if longs:
                    hits.append((p, i + 1, l.strip(), longs))

print(f'postDelayed with delay>=20000ms: {len(hits)}')
for p, line, code, dl in hits[:30]:
    print(f'\n{p}:{line}')
    print('   ', code)
    print('    delays:', dl)
