# Build tools/hook/pvzdl.c into tools/hook/libpvzdl.so (armv7, -nostdlib) and verify it.
# zig:  D:\tools\zig\zig-x86_64-windows-0.17.1\zig.exe
# py :  D:\tools\miniconda\envs\3-10\python.exe (lief + capstone)
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'pvzdl.c'
$out = Join-Path $PSScriptRoot 'libpvzdl.so'
$zig = 'D:\tools\zig\zig-x86_64-windows-0.17.1\zig.exe'
$py  = 'D:\tools\miniconda\envs\3-10\python.exe'

$zigArgs = @('cc', '-target', 'arm-linux-androideabi', '-shared', '-nostdlib', '-O2',
             '-marm', '-fPIC', '-fno-builtin', '-o', $out, $src)
& $zig @zigArgs
if ($LASTEXITCODE -ne 0) { throw "zig cc failed ($LASTEXITCODE)" }

& $py (Join-Path $PSScriptRoot 'verify_so.py') $out
if ($LASTEXITCODE -ne 0) { throw "verify failed ($LASTEXITCODE)" }
Get-Item $out | Select-Object FullName, Length
