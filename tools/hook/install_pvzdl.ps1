# Swap lib/armeabi/libpvzfast.so for tools/hook/libpvzdl.so, re-sign, install, launch, dump the hook log.
#
#   pwsh tools\hook\install_pvzdl.ps1              # base = backup\pvz_netnr-GOOD-20261207.apk
#   pwsh tools\hook\install_pvzdl.ps1 -Wait 60    # seconds to wait before dumping the log
#
# Rollback: adb install -r backup\pvz_netnr-GOOD-20261207.apk   (identical signature, keeps save data)
param(
    [string]$Base = 'backup\pvz_netnr-GOOD-20261207.apk',
    [int]$Wait = 50
)
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$adb  = 'D:\tools\scrcpy\scrcpy-win64-v5.0.1\adb.exe'
$java = 'D:\tools\jdk21\jdk-21.0.13+9\bin\java.exe'
$py   = 'D:\tools\miniconda\envs\3-10\python.exe'
$pkg  = 'com.popcap.pvz2cthd'
$act  = 'com.popcap.pvz2cthd/com.popcap.pvz2cmhd.SexyAppActivity'
$lib  = Join-Path $root 'tools\hook\libpvzdl.so'
$un   = Join-Path $root 'work\pvzdl-unsigned.apk'

$dev = (& $adb devices | Select-String 'device$')
if (-not $dev) { throw 'no adb device' }

& $py (Join-Path $root 'backup\swap_lib.py') $Base $lib $un
if ($LASTEXITCODE -ne 0) { throw 'swap_lib failed' }

Remove-Item -Recurse -Force (Join-Path $root 'signed\pvzdl*') -ErrorAction SilentlyContinue
& $java -jar (Join-Path $root 'tools\bin\uber-apk-signer.jar') -a $un -o (Join-Path $root 'signed') | Select-Object -Last 3
$signed = Get-ChildItem (Join-Path $root 'signed') -Filter 'pvzdl*-aligned-debugSigned.apk' | Select-Object -First 1
if (-not $signed) { throw 'signing produced no apk' }

& $adb shell "run-as $pkg rm -f /data/data/$pkg/files/pvzhook.log" 2>$null
& $adb install -r $signed.FullName | Select-Object -Last 1
& $adb shell am force-stop $pkg
& $adb shell am start -n $act | Select-Object -First 1
Start-Sleep -Seconds $Wait

$pid_ = (& $adb shell "pidof $pkg").Trim()
Write-Output "pid=$pid_"
Write-Output '=== pvzhook.log ==='
& $adb shell "run-as $pkg cat /data/data/$pkg/files/pvzhook.log"
Write-Output '=== maps (pvzfast / libSrc) ==='
& $adb shell "run-as $pkg cat /proc/$pid_/maps" | Select-String -Pattern 'pvzfast|libSrc.so' | Select-Object -First 6
