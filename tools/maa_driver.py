"""MaaFw driver for the PVZ2 phone: connect, screenshot, click.

Follows memory entry L-20261204-102935-ma01:
  - adb_path / address / screencap_methods / input_methods all explicit
  - readiness judged by "actually got a frame", not by connected
  - click space == ctrl.resolution (device pixels), frame space is separate
  - frames come back BGR
"""
import os
import shutil
import sys
import time

from PIL import Image

from maa.controller import AdbController
from maa.define import MaaAdbScreencapMethodEnum, MaaAdbInputMethodEnum

# adb 路径：优先 $ADB，其次 PATH；设备序列号：优先 $ANDROID_SERIAL（adb devices 里的值）
ADB = os.environ.get('ADB') or shutil.which('adb') or 'adb'
ADDRESS = os.environ.get('ANDROID_SERIAL', 'SERIAL_PLACEHOLDER')

SCREENCAP_CHAIN = [
    ('RawWithGzip', MaaAdbScreencapMethodEnum.RawWithGzip),
    ('EncodeToFileAndPull', MaaAdbScreencapMethodEnum.EncodeToFileAndPull),
    ('Encode', MaaAdbScreencapMethodEnum.Encode),
]


def save(bgr, path):
    """MaaFw hands back BGR; write as RGB PNG."""
    Image.fromarray(bgr[:, :, ::-1]).save(path)


def job_ok(job, what):
    job.wait()
    ok = job.succeeded if hasattr(job, 'succeeded') else (str(job.status).endswith('Succeeded'))
    if not ok:
        raise RuntimeError(f'{what} failed: status={getattr(job, "status", "?")}')
    return job


def connect():
    last = None
    for name, sc in SCREENCAP_CHAIN:
        for attempt in range(3):
            try:
                ctrl = AdbController(
                    adb_path=ADB,
                    address=ADDRESS,
                    screencap_methods=int(sc),
                    input_methods=int(MaaAdbInputMethodEnum.AdbShell),
                    config={},
                )
                ctrl.post_connection().wait()
                if not ctrl.connected:
                    raise RuntimeError('not connected')
                job_ok(ctrl.post_screencap(), 'screencap')
                arr = ctrl.cached_image
                if arr is None or arr.size == 0:
                    raise RuntimeError('empty frame')
                print(f'[ok] screencap={name} frame={arr.shape[1]}x{arr.shape[0]} '
                      f'resolution={ctrl.resolution}')
                return ctrl
            except Exception as e:
                last = e
                time.sleep(0.5)
        print(f'[retry] {name} unusable: {last}')
    raise RuntimeError(f'no usable screencap method, last={last}')


def grab(ctrl):
    job_ok(ctrl.post_screencap(), 'screencap')
    arr = ctrl.cached_image
    if arr is None or arr.size == 0:
        raise RuntimeError('empty frame')
    return arr


def frame_scale(ctrl, arr):
    res_w, res_h = ctrl.resolution
    fh, fw = arr.shape[0], arr.shape[1]
    return fw / res_w, fh / res_h


def click(ctrl, dx, dy):
    """Click by DEVICE pixel coordinates."""
    job_ok(ctrl.post_click(int(dx), int(dy)), f'click({dx},{dy})')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'info'
    ctrl = connect()
    if cmd == 'info':
        arr = grab(ctrl)
        sx, sy = frame_scale(ctrl, arr)
        print('frame      =', arr.shape[1], 'x', arr.shape[0])
        print('click space=', ctrl.resolution)
        print('scale      =', round(sx, 4), round(sy, 4))
        save(arr, 'shots/maa_info.png')
        print('saved shots/maa_info.png')
    elif cmd == 'shot':
        out = sys.argv[2] if len(sys.argv) > 2 else 'shots/maa_shot.png'
        arr = grab(ctrl)
        save(arr, out)
        print('saved', out, arr.shape[1], 'x', arr.shape[0])
    elif cmd == 'tap':
        x, y = int(sys.argv[2]), int(sys.argv[3])
        click(ctrl, x, y)
        print('tapped device px', x, y)
