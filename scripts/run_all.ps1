# 【模块 E】Windows PowerShell 一键演示与结果复现脚本
# 在 huffman-tool 目录下执行：powershell -ExecutionPolicy Bypass -File scripts/run_all.ps1

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path -LiteralPath "main.py")) {
    Write-Error "未找到程序入口 main.py，请确认在完整的项目目录中运行。"
    exit 1
}

function Invoke-Py {
    & python @args
    $code = $LASTEXITCODE
    if ($null -eq $code -or $code -ne 0) {
        $exitCode = if ($null -ne $code -and $code -ne 0) { $code } else { 1 }
        [Console]::Error.WriteLine("命令执行失败 (退出码 $exitCode): python $($args -join ' ')")
        exit $exitCode
    }
}

Write-Host "=== 1. Demo 小样例（8 字节：AAAAABBC） ===" -ForegroundColor Cyan
Invoke-Py main.py encode student_data/04_huffman/demo_input.txt `
    --out results/demo_compressed.bin `
    --stats results/demo_stats.tsv `
    --codes results/demo_codes.tsv
Invoke-Py main.py decode results/demo_compressed.bin --out results/demo_restored.txt
Invoke-Py main.py verify student_data/04_huffman/demo_input.txt results/demo_restored.txt
Invoke-Py main.py info results/demo_compressed.bin

Write-Host "`n=== 2. Medium 1 MiB 三种分布测试 ===" -ForegroundColor Cyan
foreach ($f in @("medium_1MiB_skewed.bin", "medium_1MiB_logs.txt", "medium_1MiB_uniform.bin")) {
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($f)
    $ext  = [System.IO.Path]::GetExtension($f)
    Invoke-Py main.py encode "student_data/04_huffman/$f" `
        --out "results/${stem}_compressed.bin" `
        --stats "results/${stem}_stats.tsv" `
        --codes "results/${stem}_codes.tsv"
    Invoke-Py main.py decode "results/${stem}_compressed.bin" --out "results/${stem}_restored${ext}"
    Invoke-Py main.py verify "student_data/04_huffman/$f" "results/${stem}_restored${ext}"
}

Write-Host "`n=== 3. Large 5 MiB 三种分布测试 ===" -ForegroundColor Cyan
foreach ($f in @("large_5MiB_skewed.bin", "large_5MiB_logs.txt", "large_5MiB_uniform.bin")) {
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($f)
    $ext  = [System.IO.Path]::GetExtension($f)
    Invoke-Py main.py encode "student_data/04_huffman/$f" `
        --out "results/${stem}_compressed.bin" `
        --stats "results/${stem}_stats.tsv" `
        --codes "results/${stem}_codes.tsv"
    Invoke-Py main.py decode "results/${stem}_compressed.bin" --out "results/${stem}_restored${ext}"
    Invoke-Py main.py verify "student_data/04_huffman/$f" "results/${stem}_restored${ext}"
}

Write-Host "`n=== 4. 拓展功能演示：双字节限长 Huffman 压缩 5 MiB 日志 ===" -ForegroundColor Cyan
Invoke-Py main.py encode student_data/04_huffman/large_5MiB_logs.txt `
    --mode pair --max-len 16 `
    --out results/large_5MiB_logs_pair_compressed.bin `
    --stats results/large_5MiB_logs_pair_stats.tsv
Invoke-Py main.py decode results/large_5MiB_logs_pair_compressed.bin --out results/large_5MiB_logs_pair_restored.txt
Invoke-Py main.py verify student_data/04_huffman/large_5MiB_logs.txt results/large_5MiB_logs_pair_restored.txt

Write-Host "`n全部 7 个官方测试文件及拓展模式压缩、解压、逐字节校验通过！" -ForegroundColor Green
exit 0
