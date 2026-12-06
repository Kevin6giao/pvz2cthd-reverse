"""Calibrate: find the two purple buttons inside the orange dialog and print
frame/device coordinates + sampled colours."""
from PIL import Image
import numpy as np

img = Image.open(r'shots\popup2.png').convert('RGB')
a = np.asarray(img).astype(int)
fh, fw = a.shape[:2]
print('frame', fw, fh)

SCALE = 1582 / 2760  # frame width / device width
r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]

# sample the candidate button pixel
for (x, y, name) in [(962, 434, 'skip'), (683, 434, 'settings'), (868, 625, 'start')]:
    print(f'{name} @frame({x},{y}) rgb=', a[y, x])

# purple mask
mask = (r > 90) & (r < 160) & (g > 45) & (g < 120) & (b > 130) & (b < 210)
print('purple px count', int(mask.sum()))

ys, xs = np.nonzero(mask)
if len(xs):
    # split into blobs by scanning x clusters
    order = np.argsort(xs)
    xs_s, ys_s = xs[order], ys[order]
    groups, cur = [], [xs_s[0]]
    for i in range(1, len(xs_s)):
        if xs_s[i] - xs_s[i - 1] > 60:
            groups.append(cur)
            cur = [xs_s[i]]
        else:
            cur.append(xs_s[i])
    groups.append(cur)
    print('blobs:', len(groups))
    for gi in groups:
        gi = np.array(gi)
        if len(gi) < 500:
            continue
        cx, cy = int(gi.mean()), int(ys_s[np.isin(xs_s, gi)].mean())
        gw = int(gi.max() - gi.min())
        print(f'  blob n={len(gi)} x~{cx} w={gw} y_center~{cy} -> device({int(cx/SCALE)},{int(cy/SCALE)})')
