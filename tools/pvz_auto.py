"""PVZ2 launch automation via MaaFw.

Flow: airplane-mode on -> start game -> watch frames -> when the cloud-save
"网络故障" dialog appears, click 跳过 (located by colour, then converted from
frame space to device pixels) -> confirm we left the dialog.

Frames are 1582x720 (scale 0.5732) in landscape; clicks need device pixels
(2760x1256). Never feed frame coords to post_click.
"""
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

from maa.controller import AdbController
from maa.define import MaaAdbScreencapMethodEnum, MaaAdbInputMethodEnum

# adb 路径：优先 $ADB，其次 PATH；设备序列号：优先 $ANDROID_SERIAL（adb devices 里的值）
ADB = os.environ.get('ADB') or shutil.which('adb') or 'adb'
ADDRESS = os.environ.get('ANDROID_SERIAL', 'SERIAL_PLACEHOLDER')
PKG = 'com.popcap.pvz2cthd'
ACT = 'com.popcap.pvz2cmhd.SexyAppActivity'


def adb(*args):
    return subprocess.run([ADB, *args], capture_output=True, text=True, timeout=60)


def save(bgr, path):
    Image.fromarray(bgr[:, :, ::-1]).save(path)


def job_ok(job, what):
    job.wait()
    ok = job.succeeded if hasattr(job, 'succeeded') else str(job.status).endswith('Succeeded')
    if not ok:
        raise RuntimeError(f'{what} failed: {getattr(job, "status", "?")}')
    return job


def connect():
    last = None
    for sc in (MaaAdbScreencapMethodEnum.RawWithGzip,
               MaaAdbScreencapMethodEnum.EncodeToFileAndPull):
        for _ in range(3):
            try:
                ctrl = AdbController(adb_path=ADB, address=ADDRESS,
                                     screencap_methods=int(sc),
                                     input_methods=int(MaaAdbInputMethodEnum.AdbShell),
                                     config={})
                ctrl.post_connection().wait()
                if not ctrl.connected:
                    raise RuntimeError('not connected')
                job_ok(ctrl.post_screencap(), 'screencap')
                arr = ctrl.cached_image
                if arr is None or arr.size == 0:
                    raise RuntimeError('empty frame')
                return ctrl
            except Exception as e:
                last = e
                time.sleep(0.6)
    raise RuntimeError(f'no screencap method: {last}')


def grab(ctrl, path=None):
    job_ok(ctrl.post_screencap(), 'screencap')
    arr = ctrl.cached_image
    if arr is None or arr.size == 0:
        raise RuntimeError('empty frame')
    if path:
        save(arr, path)
    return arr


def find_button(frame_bgr, kind='purple'):
    """Return (frame_x, frame_y, w, h) centroid of the biggest matching blob."""
    rgb = frame_bgr[:, :, ::-1].astype(int)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    if kind == 'purple':
        mask = (r > 95) & (r < 150) & (g > 55) & (g < 105) & (b > 140) & (b < 200)
    elif kind == 'orange':
        mask = (r > 175) & (g > 115) & (g < 175) & (b > 55) & (b < 130)
    else:
        raise ValueError(kind)

    ys, xs = np.nonzero(mask)
    if len(xs) < 500:
        return None
    # crude clustering by connected rows: split on x gaps > 40 px
    order = np.argsort(xs)
    xs_s, ys_s = xs[order], ys[order]
    groups, cur = [], [0]
    for i in range(1, len(xs_s)):
        if xs_s[i] - xs_s[i - 1] > 40:
            groups.append(cur)
            cur = [i]
        else:
            cur.append(i)
    groups.append(cur)

    best = None
    for gidx in groups:
        gx, gy = xs_s[gidx], ys_s[gidx]
        if len(gx) < 800:
            continue
        gw = gx.max() - gx.min()
        gh = gy.max() - gy.min()
        if gw < 60 or gh < 20:
            continue
        area = gw * gh
        if best is None or area > best[0]:
            best = (area, int(gx.mean()), int(gy.mean()), int(gw), int(gh))
    if not best:
        return None
    _, cx, cy, w, h = best
    return cx, cy, w, h


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'run'
    ctrl = connect()
    res_w, res_h = ctrl.resolution
    print(f'[ctrl] resolution={res_w}x{res_h}')

    if mode == 'probe':
        arr = grab(ctrl, 'shots/probe.png')
        fh, fw = arr.shape[:2]
        sx = fw / res_w
        print(f'[frame] {fw}x{fh} scale={sx:.4f}')
        for kind in ('purple', 'orange'):
            print(f'[{kind}]', find_button(arr, kind))
        return

    # --- full launch flow ---
    print('[1] airplane mode on')
    adb('shell', 'cmd connectivity airplane-mode enable')
    time.sleep(2)

    print('[2] restart game')
    adb('shell', 'am force-stop ' + PKG)
    time.sleep(1)
    adb('shell', 'am start -n %s/%s' % (PKG, ACT))

    deadline = time.time() + 90
    clicked = False
    while time.time() < deadline:
        time.sleep(3)
        arr = grab(ctrl)
        fh, fw = arr.shape[:2]
        if fw < fh:                      # portrait => game not foreground
            print('  (portrait frame, game not in foreground yet)')
            continue
        sx = fw / res_w
        orange = find_button(arr, 'orange')
        purple = find_button(arr, 'purple')
        tag = f'orange={orange} purple={purple}'
        if orange and purple:
            cx, cy, w, h = purple
            dx, dy = int(cx / sx), int(cy / sx)
            print(f'  dialog detected ({tag}) -> click 跳过 at device ({dx},{dy})')
            job_ok(ctrl.post_click(dx, dy), 'click')
            clicked = True
            time.sleep(2)
            arr2 = grab(ctrl, 'shots/after_skip.png')
            if find_button(arr2, 'orange') is None:
                print('  [ok] dialog gone')
                break
            print('  [warn] dialog still there')
        else:
            print('  waiting:', tag)

    print('[3] restore network')
    adb('shell', 'cmd connectivity airplane-mode disable')
    if clicked:
        time.sleep(3)
        grab(ctrl, 'shots/after_restore.png')
        print('saved shots/after_restore.png')
    print('done, clicked =', clicked)


if __name__ == '__main__':
    main()
