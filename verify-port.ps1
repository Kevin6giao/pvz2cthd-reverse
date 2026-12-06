<#
  zhiwu 便携包自检脚本（换机后先跑这个）
  用法：
    powershell -NoProfile -ExecutionPolicy Bypass -File .\verify-port.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File .\verify-port.ps1 -Java "<JDK>\bin\java.exe" -Adb "D:\...\adb.exe" -Python "D:\...\python.exe"
  只读检查，不修改任何文件。兼容 Windows PowerShell 5.1。
#>
[CmdletBinding()]
param(
    [string]$Java   = "",
    [string]$Adb    = "",
    [string]$Python = ""
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
$fail = 0

function Ok($m)   { Write-Host "  [ OK ] $m" -ForegroundColor Green }
function Bad($m)  { Write-Host "  [FAIL] $m" -ForegroundColor Red; $script:fail++ }
function Warn($m) { Write-Host "  [warn] $m" -ForegroundColor Yellow }

Write-Host ""
Write-Host "== 1. 关键文件 SHA256 ==" -ForegroundColor Cyan
$expect = @{
    'apk175\base.apk'                                   = '2b68a71ae29a2490b73e73a41b9a0cc591f5dd2ca61f1c21ce45290e8292014f'
    'signed\pvz_settimeout-aligned-debugSigned.apk'      = '11b8ba2413ab484f20b2206ca38b5a4966a39b5df213f3b062dfae1937861fd3'
    'signed\pvz_fast-aligned-debugSigned.apk'            = 'c649f52794733d3ae8c39f89645a2d246a2b3be7222f0d4d37fbff8e1b44a7cd'
    'backup\libSrc.so.original'                         = 'a35d7a905c0a91a431d98779ef18b2a96b4bd224dc1d5eb4bc59e7adb2dcb9ef'
    'backup\libSrc.so.BASELINE-20261204-f86f9d.so'      = 'f86f9df784a558a67b0828ead7ed883f8dd7ba1886a521622d5672aa335b609d'
    'dec175f\lib\armeabi\libSrc.so'                     = 'f86f9df784a558a67b0828ead7ed883f8dd7ba1886a521622d5672aa335b609d'
    'backup\libSrc.so.connect-usleep-nanosleep-patched' = 'ce249f3fac36ec6452f0ec956f7a519836b2a87f5e60478594c65acb034060e2'
    'tools\bin\apktool.jar'                             = '56d59c524fc764263ba8d345754d8daf55b1887818b15cd3b594f555d249e2db'
    'tools\bin\uber-apk-signer.jar'                     = 'e1299fd6fcf4da527dd53735b56127e8ea922a321128123b9c32d619bba1d835'
}
foreach ($k in ($expect.Keys | Sort-Object)) {
    $p = Join-Path $root $k
    if (-not (Test-Path $p)) { Bad ("缺失 " + $k); continue }
    $h = (Get-FileHash $p -Algorithm SHA256).Hash.ToLower()
    if ($h -eq $expect[$k]) {
        Ok $k
    } else {
        Bad ($k + " 哈希不符（传输损坏或被人改过）；期望 " + $expect[$k] + " 实际 " + $h)
    }
}

Write-Host ""
Write-Host "== 2. 目录树完整性 ==" -ForegroundColor Cyan
$need = @(
    'dec175f\apktool.yml',
    'dec175f\AndroidManifest.xml',
    'dec175f\lib\armeabi\libSrc.so',
    'dec175f\lib\armeabi\libpvzfast.so',
    'fact\INDEX.md',
    'backup\patch_plt.py',
    'backup\replace_entry.py',
    'tools\xref_arm.py'
)
foreach ($k in $need) {
    $p = Join-Path $root $k
    if (Test-Path $p) { Ok $k } else { Bad ("缺失 " + $k) }
}
$smali  = @(Get-ChildItem (Join-Path $root 'dec175f\smali')         -Filter *.smali -Recurse -ErrorAction SilentlyContinue).Count
$smali2 = @(Get-ChildItem (Join-Path $root 'dec175f\smali_classes2') -Filter *.smali -Recurse -ErrorAction SilentlyContinue).Count
if ($smali -gt 3000 -and $smali2 -gt 1700) {
    Ok ("smali 数量 " + $smali + " + " + $smali2 + "（预期 3110 + 1763）")
} else {
    Bad ("smali 数量异常 " + $smali + " + " + $smali2 + "（预期 3110 + 1763，解包不全）")
}

Write-Host ""
Write-Host "== 3. 外部工具链（包里不含，需自备）==" -ForegroundColor Cyan
function Probe($name, $path, $arg, $paramHint) {
    if (-not $path) {
        $c = Get-Command $name -ErrorAction SilentlyContinue
        if ($c) { $path = $c.Source }
    }
    if (-not $path -or -not (Test-Path $path)) {
        Warn ($name + " 没找到 —— 用 " + $paramHint + " 路径 指定，或装好后重跑")
        return
    }
    $out = & $path $arg 2>&1 | Select-Object -First 1
    Ok ($name + " -> " + $path + "  (" + $out + ")")
}
Probe 'java'   $Java   '-version'  '-Java'
Probe 'adb'    $Adb    'version'   '-Adb'
Probe 'python' $Python '--version' '-Python'

Write-Host ""
Write-Host "== 4. 结论 ==" -ForegroundColor Cyan
if ($fail -eq 0) {
    Write-Host "  包内文件全部校验通过，可以按 README-PORT.md 第四节跑构建。" -ForegroundColor Green
    exit 0
} else {
    Write-Host ("  " + $fail + " 项校验失败，先处理再动工（多半是传输中断，重拷对应文件即可）。") -ForegroundColor Red
    exit 1
}
