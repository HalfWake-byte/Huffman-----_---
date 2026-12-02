"""【模块 B】范式 Huffman（Canonical Huffman）码字生成与校验。

为什么要"范式化"？
    Huffman 树建好后，左 0 右 1 就能得到码字，但解码端要重建同一棵树，
    就得把树或频数表存进压缩文件。范式 Huffman 规定了一种"标准排法"：
    只要知道每个符号的码长，就能唯一地算出所有码字。
    因此压缩文件只需保存 (符号, 码长)，更省空间。

生成规则：
    1) 把出现过的符号按 (码长, 符号值) 升序排列；
    2) 第一个符号码字为 0（用其码长个 0 表示）；
    3) 之后每个符号：code = (上一个 code + 1) << (本码长 - 上一个码长)。
码长不变 => 总位数 Σ f·len 不变 => 依然最优。

例：AAAAABBC，码长 A=1, B=2, C=2
    A -> 0, B -> 10, C -> 11 ；编码 00000 10 10 11，共 11 位。
"""

from typing import List, Sequence


def canonical_codes(lengths: Sequence[int]) -> List[int]:
    """输入码长表（0 表示该符号未出现），输出码字（整数形式，配合码长解释成位串）。"""
    codes = [0] * len(lengths)
    order = sorted((l, s) for s, l in enumerate(lengths) if l > 0)
    if not order:
        return codes
    code = 0
    prev_len = order[0][0]
    for i, (l, s) in enumerate(order):
        if i > 0:
            code = (code + 1) << (l - prev_len)
        codes[s] = code
        prev_len = l
    return codes


def code_string(code: int, length: int) -> str:
    """把 (code, length) 转成 '0101' 形式的位串。"""
    return format(code, f"0{length}b") if length > 0 else ""


def code_strings(codes: Sequence[int], lengths: Sequence[int]) -> List[str]:
    return [code_string(c, l) for c, l in zip(codes, lengths)]


def is_prefix_free(codes: Sequence[int], lengths: Sequence[int]) -> bool:
    """前缀性检查：位串字典序排序后，若存在前缀关系，必然出现在相邻两项之间。"""
    strs = sorted(code_string(c, l) for c, l in zip(codes, lengths) if l > 0)
    return all(not strs[i + 1].startswith(strs[i]) for i in range(len(strs) - 1))


def kraft_sum(lengths: Sequence[int]):
    """Kraft 和 Σ 2^-len（用分数精确计算）。前缀码必 <= 1；Huffman 树是满二叉树，=1。"""
    from fractions import Fraction
    return sum((Fraction(1, 1 << l) for l in lengths if l > 0), Fraction(0))
