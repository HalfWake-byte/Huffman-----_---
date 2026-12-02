"""【模块 B】编码流程：原始字节 -> 压缩文件字节串。

流程：
    1. 切分符号（单字节 / 双字节）       symbols.to_symbols
    2. 统计频数                           freq.count_freq
    3. 建树求码长（或限长 Package-Merge） tree / limited
    4. 范式码字                           canonical.canonical_codes
    5. 逐符号编码成位流                   encode_join / encode_bitwise
    6. 打包文件头 + 位流                  fileformat.pack

两种位流生成方法（实验对比）：
    encode_bitwise : 用 BitWriter 逐符号移位拼接，直观但 Python 循环慢
    encode_join    : 预先把每个符号的码字做成 '0'/'1' 字符串，用 str.join 一次拼接，
                     再 int(bits, 2).to_bytes() 转成字节。CPython 对 2 的幂进制转换是线性时间，
                     而循环在 C 层执行，因此快得多。两者输出逐位相同。
"""

import time
import zlib
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

from . import fileformat
from .bitio import BitWriter
from .canonical import canonical_codes, code_strings
from .freq import count_freq
from .limited import package_merge_lengths
from .symbols import alphabet_size, to_symbols
from .tree import BUILDERS, code_lengths


def encode_bitwise(symbols: Sequence[int], codes: List[int], lengths: List[int]) -> Tuple[bytes, int, int]:
    w = BitWriter()
    write = w.write
    for s in symbols:
        write(codes[s], lengths[s])
    payload, pad = w.finish()
    return payload, pad, w.total_bits


def encode_join(symbols: Sequence[int], codes: List[int], lengths: List[int]) -> Tuple[bytes, int, int]:
    table = code_strings(codes, lengths)
    bits = "".join(map(table.__getitem__, symbols))
    nbits = len(bits)
    if nbits == 0:
        return b"", 0, 0
    pad = (-nbits) % 8
    payload = int(bits + "0" * pad, 2).to_bytes((nbits + pad) // 8, "big")
    return payload, pad, nbits


ENCODERS = {"join": encode_join, "bitwise": encode_bitwise}


@dataclass
class EncodeResult:
    blob: bytes
    width: int
    freq: List[int]
    lengths: List[int]
    codes: List[int]
    payload_bits: int
    payload_bytes: int
    header_size: int
    mode: int
    timings: Dict[str, float] = field(default_factory=dict)

    @property
    def distinct_symbols(self) -> int:
        return sum(1 for f in self.freq if f > 0)


def build_lengths(freq: List[int], builder: str = "minheap", max_len: int = 0) -> List[int]:
    """max_len=0 表示普通 Huffman；>0 表示限长 Huffman（Package-Merge）。"""
    if max_len and max_len > 0:
        return package_merge_lengths(freq, max_len)
    return code_lengths(BUILDERS[builder](freq), len(freq))


def encode(data: bytes, width: int = 1, builder: str = "minheap", max_len: int = 0,
           method: str = "join", raw_fallback: bool = False) -> EncodeResult:
    t = {}
    t0 = time.perf_counter()
    symbols, tail = to_symbols(data, width)
    freq = count_freq(symbols, alphabet_size(width))
    t1 = time.perf_counter(); t["count"] = t1 - t0

    lengths = build_lengths(freq, builder, max_len)
    t2 = time.perf_counter(); t["build"] = t2 - t1

    codes = canonical_codes(lengths)
    t3 = time.perf_counter(); t["canonical"] = t3 - t2

    payload, pad, nbits = ENCODERS[method](symbols, codes, lengths)
    t4 = time.perf_counter(); t["encode"] = t4 - t3

    header = fileformat.Header(
        mode=fileformat.MODE_HUFFMAN, sym_width=width, original_size=len(data),
        crc32=zlib.crc32(data),
        table=[(s, l) for s, l in enumerate(lengths) if l > 0],
        tail=tail, pad_bits=pad)
    payload_bytes = len(payload)
    if raw_fallback and header.size() + payload_bytes >= len(data) + 25:
        # 压缩无收益：改为原样存储（mode=0），保证文件不会显著变大
        header = fileformat.Header(fileformat.MODE_RAW, 1, len(data), header.crc32)
        payload = data
    blob = fileformat.pack(header, payload)
    t["pack"] = time.perf_counter() - t4

    return EncodeResult(blob, width, freq, lengths, codes, nbits, payload_bytes,
                        header.size(), header.mode, t)
