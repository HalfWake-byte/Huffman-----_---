"""【模块 C 测试】往返（压缩 -> 解压）逐字节一致：边界样例、模糊测试、所有参数组合、真实数据。"""

import os
import random

import pytest

from conftest import DATA_DIR
from huffman.decoder import decode
from huffman.encoder import encode

EDGE_CASES = {
    "empty": b"",
    "one_byte": b"A",
    "single_symbol_repeat": b"\x00" * 100000,
    "two_symbols": b"ab" * 1000 + b"a",
    "all_256_once": bytes(range(256)),
    "all_256_repeat": bytes(range(256)) * 50,
    "binary_special": b"\r\n\x00\xff\r\r\n\n\x1a" * 300,
    "odd_length": b"hello world!!",
    "fibonacci": b"".join(bytes([i]) * f for i, f in enumerate(
        [1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987, 1597, 2584, 4181, 6765])),
}

CONFIGS = [
    dict(width=1, max_len=0, builder="minheap", method="join"),
    dict(width=1, max_len=0, builder="heapq", method="bitwise"),
    dict(width=1, max_len=0, builder="twoqueue", method="join"),
    dict(width=1, max_len=12, builder="minheap", method="join"),
    dict(width=2, max_len=0, builder="minheap", method="join"),
    dict(width=2, max_len=16, builder="minheap", method="join"),
]
DECODERS = ["multi", "table", "tree"]


@pytest.mark.parametrize("name", list(EDGE_CASES))
@pytest.mark.parametrize("cfg", CONFIGS, ids=lambda c: f"w{c['width']}L{c['max_len']}{c['builder']}{c['method']}")
@pytest.mark.parametrize("dec", DECODERS)
def test_edge_cases(name, cfg, dec):
    data = EDGE_CASES[name]
    r = encode(data, **cfg)
    out, _ = decode(r.blob, method=dec)
    assert out == data


def test_fuzz_random():
    rng = random.Random(20)
    for i in range(300):
        n = rng.choice([0, 1, 2, 3, rng.randint(4, 3000)])
        alphabet = rng.randint(1, 256)
        weights = [rng.random() ** rng.choice([1, 3, 8]) for _ in range(alphabet)]
        data = bytes(rng.choices(range(alphabet), weights, k=n))
        cfg = rng.choice(CONFIGS)
        r = encode(data, **cfg)
        out, _ = decode(r.blob, method=rng.choice(DECODERS))
        assert out == data, (i, cfg)


def test_raw_fallback():
    rng = random.Random(21)
    data = bytes(rng.randrange(256) for _ in range(5000))
    r = encode(data, raw_fallback=True)
    assert r.mode == 0 and len(r.blob) == len(data) + 25
    assert decode(r.blob)[0] == data


def test_corruption_detected():
    r = encode(b"some text to compress " * 100)
    bad = bytearray(r.blob)
    bad[-3] ^= 0xFF
    with pytest.raises(ValueError):
        decode(bytes(bad))


EXPECTED_BITS = {   # 预先独立计算的最优位数（与平局规则无关）
    "demo_input.txt": 11,
    "medium_1MiB_skewed.bin": 2629640,
    "medium_1MiB_uniform.bin": 8388608,
    "medium_1MiB_logs.txt": 5416728,
    "large_5MiB_skewed.bin": 13153194,
    "large_5MiB_uniform.bin": 41943040,
    "large_5MiB_logs.txt": 27087672,
}


@pytest.mark.parametrize("fname", [f for f in EXPECTED_BITS if not f.startswith("large")])
def test_real_data(fname):
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path):
        pytest.skip("数据文件不存在")
    data = open(path, "rb").read()
    r = encode(data)
    assert r.payload_bits == EXPECTED_BITS[fname]
    assert decode(r.blob)[0] == data


@pytest.mark.slow
@pytest.mark.parametrize("fname", [f for f in EXPECTED_BITS if f.startswith("large")])
def test_real_data_large(fname):
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path):
        pytest.skip("数据文件不存在")
    data = open(path, "rb").read()
    r = encode(data)
    assert r.payload_bits == EXPECTED_BITS[fname]
    assert decode(r.blob)[0] == data
