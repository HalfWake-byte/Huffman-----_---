"""【模块 B 测试】范式码、前缀性、Kraft、位写入、文件格式、两种编码方法一致。"""

import random

from huffman import fileformat
from huffman.bitio import BitReader, BitWriter
from huffman.canonical import canonical_codes, code_strings, is_prefix_free, kraft_sum
from huffman.encoder import encode, encode_bitwise, encode_join
from huffman.freq import count_freq
from huffman.tree import huffman_lengths


def test_canonical_demo():
    lengths = [0] * 256
    lengths[65], lengths[66], lengths[67] = 1, 2, 2
    codes = canonical_codes(lengths)
    assert code_strings(codes, lengths)[65:68] == ["0", "10", "11"]


def test_prefix_free_and_kraft_random():
    rng = random.Random(10)
    for _ in range(100):
        data = bytes(rng.choice(b"abcdefghij" * rng.randint(1, 5) + bytes(range(256))) for _ in range(2000))
        lengths = huffman_lengths(count_freq(data))
        codes = canonical_codes(lengths)
        assert is_prefix_free(codes, lengths)
        assert kraft_sum(lengths) == 1


def test_prefix_checker_detects_violation():
    assert not is_prefix_free([0b1, 0b10], [1, 2])


def test_bitwriter_roundtrip():
    w = BitWriter()
    w.write(0b101, 3); w.write(0b1, 1); w.write(0b0000111, 7)
    data, pad = w.finish()
    assert pad == 5 and len(data) == 2
    assert list(BitReader(data).bits())[:11] == [1, 0, 1, 1, 0, 0, 0, 0, 1, 1, 1]


def test_two_encoders_identical():
    rng = random.Random(11)
    data = bytes(rng.choice(b"aaaaabbbccd\x00\xff") for _ in range(5000))
    lengths = huffman_lengths(count_freq(data))
    codes = canonical_codes(lengths)
    assert encode_join(data, codes, lengths) == encode_bitwise(data, codes, lengths)


def test_demo_payload_bits():
    r = encode(b"AAAAABBC")
    assert r.payload_bits == 11 and r.payload_bytes == 2
    assert r.header_size == 25 + 2 * 3
    assert len(r.blob) == 33


def test_header_pack_unpack():
    h = fileformat.Header(1, 2, 12345, 0xDEADBEEF, [(0x6520, 3), (0x4142, 5)], b"Z", 3)
    blob = fileformat.pack(h, b"\x01\x02")
    h2, payload = fileformat.unpack(blob)
    assert h2 == h and payload == b"\x01\x02"
    assert len(blob) == h.size() + 2


def test_bad_magic():
    import pytest
    with pytest.raises(ValueError):
        fileformat.unpack(b"XXXX" + bytes(40))
