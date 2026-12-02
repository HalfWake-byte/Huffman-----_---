"""【模块 A】频数统计。

Huffman 编码的第一步：统计每个符号（默认是 1 个字节，取值 0..255）出现了多少次。
必须按"字节"统计，而不是按文本字符，因为 .bin 是二进制文件，不能当文本解码。

提供两个实现，供实验对比：
    count_freq_loop    : 最朴素的 Python 循环，freq[b] += 1，O(N)
    count_freq_counter : 用 collections.Counter（内部由 C 实现计数循环），同样 O(N) 但常数小
两者结果必须完全相同（tests/test_freq.py 中验证）。
"""

from collections import Counter
from typing import Iterable, List


def count_freq_loop(symbols: Iterable[int], alphabet_size: int = 256) -> List[int]:
    """朴素版：逐个符号计数。时间 O(N)，额外空间 O(alphabet_size)。"""
    freq = [0] * alphabet_size
    for s in symbols:
        freq[s] += 1
    return freq


def count_freq_counter(symbols: Iterable[int], alphabet_size: int = 256) -> List[int]:
    """快速版：Counter 在 C 层完成计数，再转成定长列表。时间 O(N + alphabet_size)。"""
    freq = [0] * alphabet_size
    for s, c in Counter(symbols).items():
        freq[s] = c
    return freq


# 默认使用快速版
count_freq = count_freq_counter
