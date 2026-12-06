#!/usr/bin/env python3
"""Dump decompiled body of a class from an APK using androguard."""
import sys
from androguard.core.apk import APK
from androguard.misc import AnalyzeAPK

apk_path = sys.argv[1]
target = sys.argv[2]

a, ds, dx = AnalyzeAPK(apk_path)
for d in ds:
    for c in d.get_classes():
        name = c.get_name()
        if target in name:
            print('=' * 70)
            print('CLASS', name, '  super:', c.get_superclassname())
            print('=' * 70)
            for m in c.get_methods():
                print(c.get_source().replace('\\n', '\n') if False else '')
            print(c.get_source())
