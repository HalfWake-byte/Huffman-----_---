"""【模块 B】位级读写。

计算机文件以"字节"(8 位)为最小单位，但 Huffman 码字长度不固定（1 位、3 位、9 位……），
因此需要一个"位缓冲区"：把码字一位一位（或一段一段）拼起来，攒满 8 位就输出一个字节。
最后不足 8 位时在末尾补 0（填充位 padding），并记录补了几位。

约定：高位在前（MSB-first），即先写入的位放在字节的最高位。
"""

from typing import Iterator, Tuple


class BitWriter:
    """位写入器：acc 是位累加器，nbits 是 acc 中尚未输出的位数。"""

    def __init__(self):
        self.out = bytearray()
        self.acc = 0
        self.nbits = 0
        self.total_bits = 0

    def write(self, code: int, length: int) -> None:
        self.acc = (self.acc << length) | code
        self.nbits += length
        self.total_bits += length
        while self.nbits >= 8:
            self.nbits -= 8
            self.out.append((self.acc >> self.nbits) & 0xFF)
        self.acc &= (1 << self.nbits) - 1  # 只保留未输出的低位，防止整数无限变大

    def finish(self) -> Tuple[bytes, int]:
        """补齐最后一个字节，返回 (字节串, 填充位数)。"""
        pad = 0
        if self.nbits > 0:
            pad = 8 - self.nbits
            self.out.append((self.acc << pad) & 0xFF)
            self.acc = 0
            self.nbits = 0
        return bytes(self.out), pad


class BitReader:
    """位读取器：逐位迭代字节串（用于最朴素的逐位走树解码）。"""

    def __init__(self, data: bytes):
        self.data = data

    def bits(self) -> Iterator[int]:
        for byte in self.data:
            for shift in range(7, -1, -1):
                yield (byte >> shift) & 1
