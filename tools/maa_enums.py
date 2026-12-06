from maa.define import MaaAdbScreencapMethodEnum, MaaAdbInputMethodEnum

print('screencap methods:')
for k, v in MaaAdbScreencapMethodEnum.__members__.items():
    print(' ', k, int(v))
print('\ninput methods:')
for k, v in MaaAdbInputMethodEnum.__members__.items():
    print(' ', k, int(v))
