"""【模块 B】压缩文件 (.bin) 格式：打包与解析。

所有多字节整数均为小端序 (little-endian)。

 偏移  长度        字段            说明
 0     4 B         magic           b"HUF1"，用于识别文件类型
 4     1 B         version         格式版本，当前为 1
 5     1 B         mode            0 = 原样存储（压缩无收益时的回退），1 = Huffman
 6     1 B         sym_width       符号宽度：1 = 单字节符号，2 = 双字节符号（拓展）
 7     8 B         original_size   原文件字节数；解码时据此停止，因此填充位不会被误解码
 15    4 B         crc32           原文件 CRC32，解压后自校验
 19    4 B         num_symbols k   码长表项数（出现过的不同符号数）
 23    k*(w+1) B   码长表          k 个 (符号[w 字节, 大端], 码长[1 字节])，按符号升序
 ..    1 B         tail_len        尾部字节数（仅双字节模式奇数长度时为 1，否则 0）
 ..    tail_len B  tail            尾部原始字节
 ..    1 B         pad_bits        payload 最后一个字节中的填充位数 (0..7)
 ..    其余        payload         Huffman 编码位流（MSB-first）

单字节模式头部大小 = 25 + 2k 字节。例：demo（k=3）头部 31 B + 负载 2 B = 33 B。
码长只需要 1 字节：本工具最长码长不会超过 255（实际数据中最长仅 9 位）。
"""

import struct
from dataclasses import dataclass, field
from typing import List, Tuple

MAGIC = b"HUF1"
VERSION = 1
MODE_RAW = 0
MODE_HUFFMAN = 1
_FIXED = struct.Struct("<4sBBBQII")  # 23 字节


@dataclass
class Header:
    mode: int
    sym_width: int
    original_size: int
    crc32: int
    table: List[Tuple[int, int]] = field(default_factory=list)  # [(符号, 码长)]
    tail: bytes = b""
    pad_bits: int = 0

    def size(self) -> int:
        return _FIXED.size + len(self.table) * (self.sym_width + 1) + 1 + len(self.tail) + 1


def pack(header: Header, payload: bytes) -> bytes:
    parts = [_FIXED.pack(MAGIC, VERSION, header.mode, header.sym_width,
                         header.original_size, header.crc32, len(header.table))]
    w = header.sym_width
    for sym, length in header.table:
        if not 0 < length <= 255:
            raise ValueError("码长必须在 1..255")
        parts.append(sym.to_bytes(w, "big") + bytes([length]))
    parts.append(bytes([len(header.tail)]) + header.tail)
    parts.append(bytes([header.pad_bits]))
    parts.append(payload)
    return b"".join(parts)


def unpack(blob: bytes) -> Tuple[Header, bytes]:
    if len(blob) < _FIXED.size:
        raise ValueError("文件太短，不是合法的压缩文件")
    magic, ver, mode, w, size, crc, k = _FIXED.unpack_from(blob, 0)
    if magic != MAGIC:
        raise ValueError("magic 不匹配，不是本工具生成的压缩文件")
    if ver != VERSION:
        raise ValueError(f"不支持的版本 {ver}")
    if w not in (1, 2):
        raise ValueError(f"非法符号宽度 {w}")
    pos = _FIXED.size
    table = []
    for _ in range(k):
        sym = int.from_bytes(blob[pos:pos + w], "big")
        table.append((sym, blob[pos + w]))
        pos += w + 1
    tail_len = blob[pos]; pos += 1
    tail = blob[pos:pos + tail_len]; pos += tail_len
    pad = blob[pos]; pos += 1
    return Header(mode, w, size, crc, table, tail, pad), blob[pos:]
