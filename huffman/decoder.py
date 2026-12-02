"""【模块 C】解码流程：压缩文件字节串 -> 原始字节。

先解析文件头得到 (符号, 码长) 表，用范式规则重建码字，然后解码位流。
提供三种解码方法（实验对比）：

1) tree   逐位走树：从根出发，读到 0 走左、1 走右，到叶子输出符号并回到根。
          时间 O(B)，B 为总位数；Python 中每一位一次循环，最慢，作为基线。

2) table  单符号查表：设最长码长为 M，建一张 2^M 项的表。
          对码字 c（长度 l），所有以 c 开头的 M 位整数都映射到 (符号, l)。
          每次窥视接下来的 M 位，一次查表得到一个符号，再消耗 l 位。时间 O(N)。

3) multi  多符号查表（默认）：表宽 K（一般取 2M，限制在 12~16 位）。表项存放"这 K 位能完整解出的所有符号"
          及消耗的位数。每次查表可输出多个符号（skewed 数据平均约 5 个），循环次数更少。

停止条件：已输出 original_size 个字节（而不是位流读完），因此末尾填充位不会被误解码。
若最长码长 > 16（极端频数分布），查表法的表过大，自动退回 tree 方法。
"""

import time
import zlib
from typing import Dict, List, Tuple

from . import fileformat
from .canonical import canonical_codes
from .symbols import symbol_bytes

MAX_TABLE_BITS = 16


def _codes_from_table(table: List[Tuple[int, int]]) -> Tuple[List[int], List[int], List[int]]:
    """从 (符号, 码长) 表重建范式码字。为节省内存只在出现过的符号上操作。"""
    syms = [s for s, _ in table]
    lens = [l for _, l in table]
    codes = canonical_codes(lens)  # 对"局部下标"做范式编码，与编码端按 (码长, 符号) 排序一致
    return syms, lens, codes


# ---------------------------------------------------------------- 方法 1：逐位走树
def decode_tree(payload: bytes, syms, lens, codes, n_symbols: int, width: int) -> bytes:
    # 用数组表示二叉树：left[i]/right[i] 为孩子编号，leaf[i] 为叶子对应的原始字节（内部节点为 None）
    left, right, leaf = [-1], [-1], [None]
    for s, l, c in zip(syms, lens, codes):
        node = 0
        for i in range(l - 1, -1, -1):
            bit = (c >> i) & 1
            child = right if bit else left
            if child[node] == -1:
                child[node] = len(leaf)
                left.append(-1); right.append(-1); leaf.append(None)
            node = child[node]
        leaf[node] = symbol_bytes(s, width)

    out = bytearray()
    count = 0
    node = 0
    if n_symbols == 0:
        return b""
    for byte in payload:
        for shift in range(7, -1, -1):
            node = right[node] if (byte >> shift) & 1 else left[node]
            v = leaf[node]
            if v is not None:
                out += v
                count += 1
                if count == n_symbols:
                    return bytes(out)
                node = 0
    raise ValueError("位流提前结束，文件可能已损坏")


# ---------------------------------------------------------------- 方法 2：单符号查表
def _single_table(syms, lens, codes, width: int, m: int):
    t_out = [None] * (1 << m)
    t_len = [0] * (1 << m)
    for s, l, c in zip(syms, lens, codes):
        b = symbol_bytes(s, width)
        start = c << (m - l)
        for idx in range(start, start + (1 << (m - l))):
            t_out[idx] = b
            t_len[idx] = l
    return t_out, t_len


def decode_table(payload: bytes, syms, lens, codes, n_symbols: int, width: int) -> bytes:
    m = max(lens)
    t_out, t_len = _single_table(syms, lens, codes, width, m)
    data = payload + bytes((m + 7) // 8 + 1)   # 末尾补 0，保证窥视 m 位时不越界
    mask = (1 << m) - 1
    out = bytearray()
    acc = nbits = pos = 0
    for _ in range(n_symbols):
        while nbits < m:
            acc = (acc << 8) | data[pos]; pos += 1; nbits += 8
        idx = (acc >> (nbits - m)) & mask
        out += t_out[idx]
        nbits -= t_len[idx]
        acc &= (1 << nbits) - 1
    return bytes(out)


# ---------------------------------------------------------------- 方法 3：多符号查表
def _multi_table(syms, lens, codes, width: int, m: int, k: int):
    s_out, s_len = _single_table(syms, lens, codes, width, m)
    mask_m = (1 << m) - 1
    t_out = [b""] * (1 << k)
    t_bits = [0] * (1 << k)
    for idx in range(1 << k):
        buf = bytearray()
        used = 0
        while True:
            r = k - used                       # 还剩 r 位可用
            if r >= m:
                peek = (idx >> (r - m)) & mask_m
            else:
                peek = (idx & ((1 << r) - 1)) << (m - r)
            l = s_len[peek]
            if l == 0 or l > r:                # 无效前缀(仅单符号情况) 或 下一个码字不完整，留到下次
                break
            buf += s_out[peek]
            used += l
        t_out[idx] = bytes(buf)
        t_bits[idx] = used
    return t_out, t_bits


def multi_table_bits(m: int, n_symbols: int) -> int:
    """计算 multi 宽表解码器的主表位宽 K：
    符号总数较少(<4096)时直接取 K=M；否则取 K=min(16, max(12, 2M))。"""
    return m if n_symbols < 4096 else max(m, min(MAX_TABLE_BITS, max(12, 2 * m)))


def decode_multi(payload: bytes, syms, lens, codes, n_symbols: int, width: int) -> bytes:
    m = max(lens)
    k = multi_table_bits(m, n_symbols)
    t_out, t_bits = _multi_table(syms, lens, codes, width, m, k)
    target = n_symbols * width
    data = payload + bytes((k + 7) // 8 + 1)
    mask = (1 << k) - 1
    out = bytearray()
    acc = nbits = pos = 0
    while len(out) < target:
        while nbits < k:
            acc = (acc << 8) | data[pos]; pos += 1; nbits += 8
        idx = (acc >> (nbits - k)) & mask
        used = t_bits[idx]
        if not used:
            raise ValueError("遇到无效码字，文件可能已损坏")
        out += t_out[idx]
        nbits -= used
        acc &= (1 << nbits) - 1
    del out[target:]       # 最后一次查表可能多解出填充位对应的符号，截掉
    return bytes(out)


DECODERS = {"tree": decode_tree, "table": decode_table, "multi": decode_multi}


def decode(blob: bytes, method: str = "multi", check_crc: bool = True) -> Tuple[bytes, Dict]:
    t0 = time.perf_counter()
    header, payload = fileformat.unpack(blob)
    info = {"header": header, "method": method, "main_table_entries": 0, "aux_table_entries": 0}
    if header.mode == fileformat.MODE_RAW:
        data = payload[:header.original_size]
    else:
        w = header.sym_width
        n_symbols = (header.original_size - len(header.tail)) // w
        if not header.table:
            body = b""
        else:
            syms, lens, codes = _codes_from_table(header.table)
            m = max(lens)
            used = method
            if method != "tree" and m > MAX_TABLE_BITS:
                used = "tree"                  # 码长过长，查表法表太大，退回走树
            info["method"] = used
            if used == "table":
                info["main_table_entries"] = 1 << m
            elif used == "multi":
                k = multi_table_bits(m, n_symbols)
                info["main_table_entries"] = 1 << k
                info["aux_table_entries"] = 1 << m
            body = DECODERS[used](payload, syms, lens, codes, n_symbols, w)
        data = body + header.tail
    info["time"] = time.perf_counter() - t0
    if len(data) != header.original_size:
        raise ValueError("解码长度与文件头记录不一致")
    if check_crc and zlib.crc32(data) != header.crc32:
        raise ValueError("CRC32 校验失败：解压结果与原文件不一致")
    return data, info
