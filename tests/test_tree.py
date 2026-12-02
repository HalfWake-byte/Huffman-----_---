"""【模块 A 测试】频数统计、最小堆、三种建树方法、限长 Huffman。"""

import heapq
import random

import pytest

from huffman.freq import count_freq_counter, count_freq_loop
from huffman.limited import package_merge_lengths
from huffman.minheap import MinHeap
from huffman.tree import BUILDERS, code_lengths, internal_weight_sum


def cost(freq, lengths):
    return sum(f * l for f, l in zip(freq, lengths))


def reference_cost(freq):
    """独立的参考实现：最优总位数 = 所有合并权值之和（只算数值，不建树）。"""
    h = [f for f in freq if f > 0]
    if len(h) <= 1:
        return sum(h)
    heapq.heapify(h)
    total = 0
    while len(h) > 1:
        a = heapq.heappop(h); b = heapq.heappop(h)
        total += a + b
        heapq.heappush(h, a + b)
    return total


def test_freq_two_versions_agree():
    rng = random.Random(1)
    data = bytes(rng.randrange(256) for _ in range(10000))
    assert count_freq_loop(data) == count_freq_counter(data)
    assert sum(count_freq_loop(data)) == len(data)


def test_freq_demo():
    f = count_freq_counter(b"AAAAABBC")
    assert f[65] == 5 and f[66] == 2 and f[67] == 1 and sum(f) == 8


def test_minheap_sorts():
    rng = random.Random(2)
    xs = [rng.randrange(1000) for _ in range(500)]
    h = MinHeap([((x, i), x) for i, x in enumerate(xs[:250])])
    for i, x in enumerate(xs[250:]):
        h.push((x, 1000 + i), x)
    out = [h.pop()[1] for _ in range(len(h))]
    assert out == sorted(xs)


def test_minheap_empty():
    with pytest.raises(IndexError):
        MinHeap().pop()


@pytest.mark.parametrize("name", list(BUILDERS))
def test_demo_lengths(name):
    freq = count_freq_counter(b"AAAAABBC")
    lengths = code_lengths(BUILDERS[name](freq))
    assert lengths[65] == 1 and lengths[66] == 2 and lengths[67] == 2
    assert cost(freq, lengths) == 11


@pytest.mark.parametrize("name", list(BUILDERS))
def test_builders_optimal_random(name):
    rng = random.Random(3)
    for _ in range(200):
        k = rng.randint(2, 256)
        freq = [0] * 256
        for s in rng.sample(range(256), k):
            freq[s] = rng.randint(1, 10000)
        root = BUILDERS[name](freq)
        lengths = code_lengths(root)
        assert cost(freq, lengths) == reference_cost(freq) == internal_weight_sum(root)


@pytest.mark.parametrize("name", list(BUILDERS))
def test_builders_degenerate(name):
    assert BUILDERS[name]([0] * 256) is None
    freq = [0] * 256
    freq[7] = 100
    lengths = code_lengths(BUILDERS[name](freq))
    assert lengths[7] == 1 and sum(lengths) == 1


def test_fibonacci_deep_tree():
    """斐波那契频数会产生最深（最不平衡）的树：n 个符号最长码长 n-1。"""
    fib = [1, 1]
    while len(fib) < 30:
        fib.append(fib[-1] + fib[-2])
    freq = fib + [0] * (256 - len(fib))
    lengths = code_lengths(BUILDERS["minheap"](freq))
    assert max(lengths) == 29


def test_package_merge_equals_huffman_when_unconstrained():
    rng = random.Random(4)
    for _ in range(100):
        freq = [rng.choice([0, 0, rng.randint(1, 5000)]) for _ in range(256)]
        if sum(1 for f in freq if f) < 2:
            continue
        assert cost(freq, package_merge_lengths(freq, 32)) == reference_cost(freq)


def test_package_merge_respects_limit_and_is_optimal_small():
    """小规模下穷举所有满足 Kraft 不等式的码长组合，验证 Package-Merge 最优。"""
    import itertools
    from fractions import Fraction
    rng = random.Random(5)
    for _ in range(40):
        n = rng.randint(2, 6)
        L = rng.randint((n - 1).bit_length(), 4)
        freq = [rng.randint(1, 50) for _ in range(n)]
        pm = package_merge_lengths(freq, L)
        assert max(pm) <= L
        assert sum(Fraction(1, 1 << l) for l in pm) <= 1
        best = min(cost(freq, ls) for ls in itertools.product(range(1, L + 1), repeat=n)
                   if sum(Fraction(1, 1 << l) for l in ls) <= 1)
        assert cost(freq, pm) == best


def test_package_merge_fibonacci_limit():
    fib = [1, 1]
    while len(fib) < 30:
        fib.append(fib[-1] + fib[-2])
    freq = fib + [0] * 226
    pm = package_merge_lengths(freq, 12)
    assert max(pm) == 12
    assert cost(freq, pm) >= reference_cost(freq)


def test_package_merge_infeasible():
    with pytest.raises(ValueError):
        package_merge_lengths([1] * 256, 7)
