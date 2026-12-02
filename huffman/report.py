"""【模块 E】结果文件输出：stats.tsv / codes.tsv，以及熵等统计量。

stats.tsv 列名严格按作业说明：
    file  input_bytes  distinct_symbols  payload_bits  payload_bytes  roundtrip_ok
codes.tsv 列名严格按作业说明（单字节模式）：
    byte  frequency  code
双字节模式下第一列为 symbol（4 位十六进制，如 6520 表示字节 0x65 0x20 = "e "）。
"""

import math
import os
from typing import List, Optional

STATS_HEADER = ["file", "input_bytes", "distinct_symbols", "payload_bits", "payload_bytes", "roundtrip_ok"]


def entropy_bits_per_symbol(freq: List[int]) -> float:
    """零阶香农熵 H = -Σ p log2 p（单位：位/符号）。Huffman 平均码长 L 满足 H <= L < H+1。"""
    n = sum(freq)
    if n == 0:
        return 0.0
    return -sum(f / n * math.log2(f / n) for f in freq if f > 0)


def _ensure_dir(path: str) -> None:
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)


def write_stats(path: str, filename: str, res, roundtrip_ok: Optional[bool], input_bytes: int) -> None:
    _ensure_dir(path)
    if roundtrip_ok is None:
        rt_str = "unverified"
    else:
        rt_str = "true" if roundtrip_ok else "false"
    row = [os.path.basename(filename), input_bytes, res.distinct_symbols,
           res.payload_bits, res.payload_bytes, rt_str]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(STATS_HEADER) + "\n")
        f.write("\t".join(map(str, row)) + "\n")


def write_codes(path: str, res) -> None:
    from .canonical import code_string
    _ensure_dir(path)
    first = "byte" if res.width == 1 else "symbol"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{first}\tfrequency\tcode\n")
        for s, (fr, l) in enumerate(zip(res.freq, res.lengths)):
            if l > 0:
                name = str(s) if res.width == 1 else f"{s:04x}"
                f.write(f"{name}\t{fr}\t{code_string(res.codes[s], l)}\n")
