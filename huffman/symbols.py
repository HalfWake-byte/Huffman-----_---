"""【模块 D · 拓展 2】符号切分：单字节符号 / 双字节符号。

普通 Huffman 以 1 个字节为一个符号（字母表大小 256）。
双字节 Huffman 把相邻两个字节 (b0, b1) 当作一个符号，符号值 = b0*256 + b1
（字母表大小 65536）。这样能捕捉"相邻字节的相关性"，例如日志中的 "e "、"er"、"20" 等
高频组合，平均每字节位数可以低于单字节熵。代价是码表变大（头部开销增加）。

文件长度为奇数时，最后 1 个字节无法凑成一对，作为"尾部字节"原样存入文件头。
"""

import sys
from array import array
from typing import Sequence, Tuple


def alphabet_size(width: int) -> int:
    return 1 << (8 * width)


def to_symbols(data: bytes, width: int) -> Tuple[Sequence[int], bytes]:
    """把字节串切成符号序列，返回 (符号序列, 尾部剩余字节)。"""
    if width == 1:
        return data, b""
    if width == 2:
        even = len(data) - (len(data) % 2)
        arr = array("H")
        arr.frombytes(data[:even])
        if sys.byteorder == "little":   # 统一成大端：符号值 = b0*256 + b1
            arr.byteswap()
        return arr, data[even:]
    raise ValueError("width 只能是 1 或 2")


def symbol_bytes(sym: int, width: int) -> bytes:
    """符号值 -> 它代表的原始字节。"""
    return sym.to_bytes(width, "big")
