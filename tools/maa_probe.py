"""Probe the installed MaaFw python API surface."""
import maa
print('maa version:', getattr(maa, '__version__', '?'))

import maa.controller as c
print('\ncontroller module attrs:')
print([n for n in dir(c) if not n.startswith('_')])

import maa.define as d
print('\ndefine module attrs (filtered):')
print([n for n in dir(d) if not n.startswith('_')])

try:
    from maa.controller import AdbController
    import inspect
    print('\nAdbController signature:')
    print(inspect.signature(AdbController.__init__))
    print('\npublic methods:')
    print([n for n in dir(AdbController) if not n.startswith('_')])
except Exception as e:
    print('AdbController error:', e)

try:
    from maa.toolkit import Toolkit
    print('\nToolkit attrs:', [n for n in dir(Toolkit) if not n.startswith('_')])
except Exception as e:
    print('Toolkit error:', e)
