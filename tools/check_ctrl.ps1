<#
    check_ctrl.ps1 — 扫文本文件里的控制字符污染

    背景：用 PowerShell 双引号字符串处理含反引号的文本（markdown 行内代码、代码片段）时，
    `v `a `r `t `n `0 `b `f `e 会被当成转义序列，静默变成 VT/BEL/CR/TAB/LF/NUL/BS/FF/ESC。
    症状是文件"看着正常"，但链接首字符或代码段首字母消失，或一行被凭空切成两行。
    本脚本把这种静默损坏变成显式报错。

    用法：.\tools\check_ctrl.ps1                 扫当前目录
          .\tools\check_ctrl.ps1 fact\ tools\    扫指定目录
          .\tools\check_ctrl.ps1 fact\INDEX.md   单独查一个文件（不看扩展名）

    退出码：0 = 干净；1 = 有污染
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string[]]$Paths = @('.')
)

# 扫目录时只看这些扩展名；显式指定的单个文件不受此限制
$Ext = @('.md', '.ps1', '.py', '.json', '.yaml', '.yml', '.txt', '.c', '.h', '.s', '.smali', '.xml')

# 跳过解包树与二进制产物目录，避免扫几万个文件
$skipRe = '\\\.git\\|\\node_modules\\|\\dec175f\\|\\apk175\\|\\work\\|\\shots\\'

# 允许 TAB(09)/LF(0A)/CRLF(0D 0A)；孤立 CR 与其余 C0 控制字符都算污染。
# 用单引号写正则：\r \n 交给 .NET 正则解析，避免 PowerShell 先转义一遍。
$re = [regex]'[\x00-\x08\x0B\x0C\x0E-\x1F]|\r(?!\n)'

$badFiles = 0
$badHits = 0

foreach ($root in $Paths) {
    $isDir = Test-Path $root -PathType Container
    $files = if ($isDir) {
        Get-ChildItem $root -Recurse -File -ErrorAction SilentlyContinue
    }
    else {
        Get-Item $root -ErrorAction SilentlyContinue
    }

    foreach ($f in $files) {
        if ($isDir -and ($Ext -notcontains $f.Extension)) { continue }
        if ($f.FullName -match $skipRe) { continue }

        $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
        $m = $re.Matches($t)
        if ($m.Count -eq 0) { continue }

        $badFiles++
        foreach ($hit in $m) {
            $badHits++
            # 行号按 LF 计数，够定位；上下文里的控制字符统一显示成 ·，否则终端会直接吞掉
            $line = ($t.Substring(0, $hit.Index) -split "`n").Count
            $a = [Math]::Max(0, $hit.Index - 30)
            $ctx = $t.Substring($a, [Math]::Min(62, $t.Length - $a)) -replace '[\x00-\x1F]', '·'
            Write-Output ('{0}({1}) U+{2:X4}  …{3}…' -f $f.FullName, $line, [int][char]$hit.Value, $ctx)
        }
    }
}

if ($badHits -eq 0) {
    Write-Output 'OK — 无控制字符污染'
    exit 0
}
Write-Output ('FAIL — {0} 个文件，{1} 处污染' -f $badFiles, $badHits)
Write-Output '还原表：U+000B→`v  U+0007→`a  U+000D→`r  U+0009→`t  U+000A→`n  U+0000→`0  U+0008→`b  U+000C→`f'
exit 1