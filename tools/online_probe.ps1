# One-shot end-to-end probe for the "online + V202 login" build.
#
#   pwsh tools\online_probe.ps1            # boot 80s, enter map, tap 签到, dump log
#   pwsh tools\online_probe.ps1 -Boot 60 -TapSign
#
# Requires backup\pvz_online-20261210.apk installed (GetNetworkStatus -> 1,
# libSrc.so netmsgfix, side-car with deferred V202 reply) plus the gates:
#   files/pvz_ok_V202  files/pvz_pay_V202  files/pvz_ok_P49  files/pvz_ok_P100
#
# What the log should show, in order:
#   req V202 -> held V202 bytes=265 -> (进地图) -> tick V202 bytes=265 -> req P49 / P100
# then tapping 签到 must NOT pop 网络异常, and a new req name should appear.
param(
    [int]$Boot = 80,
    [int]$Wait = 25,
    [switch]$TapSign = $true
)
$ErrorActionPreference = 'Stop'
$adb  = 'D:\tools\scrcpy\scrcpy-win64-v5.0.1\adb.exe'
$pkg  = 'com.popcap.pvz2cthd'
$act  = 'com.popcap.pvz2cthd/com.popcap.pvz2cmhd.SexyAppActivity'
$py   = 'D:\tools\miniconda\envs\3-10\python.exe'
$root = (Get-Location).Path

if (-not (& $adb devices | Select-String 'device$')) { throw 'adb: no device (USB dropped? replug and retry)' }

& $adb shell "run-as $pkg rm -f /data/data/$pkg/files/pvzhook.log" 2>$null
& $adb shell "run-as $pkg cp /data/local/tmp/v202.json /data/data/$pkg/files/pvz_pay_V202" 2>$null
foreach ($g in 'V202','P49','P100') { & $adb shell "run-as $pkg touch /data/data/$pkg/files/pvz_ok_$g" }
& $adb shell am force-stop $pkg
& $adb shell am start -n $act | Select-Object -First 1
Write-Output "[1] boot ${Boot}s"
Start-Sleep -Seconds $Boot

Write-Output "[2] tap 开始游戏 (1449,1074)"
& $adb shell input tap 1449 1074
Start-Sleep -Seconds $Wait

Write-Output "[3] tap 签到 (715,68)"
& $adb shell input tap 715 68
Start-Sleep -Seconds 6
cmd /c "`"$adb`" exec-out screencap -p > `"$root\work\probe_sign.png`""
& $py (Join-Path $root 'work\find_btn.py') (Join-Path $root 'work\probe_sign.png')

Write-Output "[4] request histogram"
& $adb shell "run-as $pkg cat /data/data/$pkg/files/pvzhook.log" |
    Select-String -Pattern '^\[pvz\] req ' | ForEach-Object { $_.Line } |
    Group-Object | Sort-Object Count -Descending | Select-Object Count, Name
Write-Output "[5] held / tick / flush"
& $adb shell "run-as $pkg cat /data/data/$pkg/files/pvzhook.log" |
    Select-String -Pattern 'held |tick |flush ' | ForEach-Object { $_.Line }
Write-Output "[6] screenshot: work/probe_sign.png (紫色按钮存在 = 还有弹窗)"
