#!/usr/bin/env bash
# 【模块 E】Linux / macOS 一键演示与结果复现脚本
set -euo pipefail
cd "$(dirname "$0")/.."

echo "=== 1. Demo 小样例（8 字节：AAAAABBC） ==="
python3 main.py encode student_data/04_huffman/demo_input.txt \
    --out results/demo_compressed.bin \
    --stats results/demo_stats.tsv \
    --codes results/demo_codes.tsv
python3 main.py decode results/demo_compressed.bin --out results/demo_restored.txt
cmp student_data/04_huffman/demo_input.txt results/demo_restored.txt
python3 main.py info results/demo_compressed.bin

echo ""
echo "=== 2. Medium 1 MiB & Large 5 MiB 全部 6 个文件 ==="
for f in medium_1MiB_skewed.bin medium_1MiB_logs.txt medium_1MiB_uniform.bin \
         large_5MiB_skewed.bin  large_5MiB_logs.txt  large_5MiB_uniform.bin; do
    stem="${f%.*}"
    ext=".${f##*.}"
    python3 main.py encode "student_data/04_huffman/$f" \
        --out "results/${stem}_compressed.bin" \
        --stats "results/${stem}_stats.tsv" \
        --codes "results/${stem}_codes.tsv"
    python3 main.py decode "results/${stem}_compressed.bin" --out "results/${stem}_restored${ext}"
    cmp "student_data/04_huffman/$f" "results/${stem}_restored${ext}"
done

echo ""
echo "=== 3. 拓展功能演示：双字节限长 Huffman 压缩 5 MiB 日志 ==="
python3 main.py encode student_data/04_huffman/large_5MiB_logs.txt \
    --mode pair --max-len 16 \
    --out results/large_5MiB_logs_pair_compressed.bin \
    --stats results/large_5MiB_logs_pair_stats.tsv
python3 main.py decode results/large_5MiB_logs_pair_compressed.bin --out results/large_5MiB_logs_pair_restored.txt
cmp student_data/04_huffman/large_5MiB_logs.txt results/large_5MiB_logs_pair_restored.txt

echo "全部测试与 cmp 逐字节比对通过！"
