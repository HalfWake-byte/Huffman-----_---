"""【模块 A · 拓展 1】限长 Huffman 编码：Package-Merge 算法。

问题：普通 Huffman 的最长码长可能很长（最坏情况下与符号数同阶，例如斐波那契频数）。
码长太长会让查表解码的表变得巨大（表大小 = 2^最长码长）。
限长 Huffman 要求所有码长 <= L，并在此约束下使总位数 Σ f·len 最小。

Package-Merge（Larmore & Hirschberg, 1990）思路：
    把"给符号 s 的码长 +1"看作一枚面值 2^-level、重量 f(s) 的"硬币"。
    1) 初始列表 = 所有叶子，按频数升序；
    2) 重复 L-1 次：把当前列表相邻两两"打包"(package)，包的重量 = 两者之和；
       再与原始叶子列表按重量"归并"(merge)，得到新列表；
    3) 取最终列表中最轻的 2n-2 项，符号 s 在这些项中（展开后）出现的次数就是它的码长。
时间 O(nL)，空间 O(nL)。当 L >= 普通 Huffman 的最长码长时，结果与普通 Huffman 的总位数相同。

可行性：n 个符号至少需要 2^L >= n，否则无法用长度 <= L 的前缀码区分。
"""

from typing import List, Tuple, Union

# 列表中的项：(重量, 内容)。内容是叶子符号 int，或者一个"包" (左项内容, 右项内容)。
Item = Tuple[int, Union[int, tuple]]


def _merge(a: List[Item], b: List[Item]) -> List[Item]:
    """归并两个按重量升序的列表；重量相同时叶子(a)优先。"""
    out: List[Item] = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i][0] <= b[j][0]:
            out.append(a[i]); i += 1
        else:
            out.append(b[j]); j += 1
    out.extend(a[i:])
    out.extend(b[j:])
    return out


def package_merge_lengths(freq: List[int], max_len: int) -> List[int]:
    alphabet = len(freq)
    lengths = [0] * alphabet
    syms = sorted((f, s) for s, f in enumerate(freq) if f > 0)
    n = len(syms)
    if n == 0:
        return lengths
    if n == 1:
        lengths[syms[0][1]] = 1
        return lengths
    if max_len < 1 or (1 << max_len) < n:
        raise ValueError(f"max_len={max_len} 太小：{n} 个符号至少需要 {(n - 1).bit_length()} 位")

    leaves: List[Item] = [(f, s) for f, s in syms]
    cur = leaves
    for _ in range(max_len - 1):
        packages = [(cur[i][0] + cur[i + 1][0], (cur[i][1], cur[i + 1][1]))
                    for i in range(0, len(cur) - 1, 2)]
        cur = _merge(leaves, packages)

    # 取最轻的 2n-2 项，展开计数
    stack = [content for _, content in cur[:2 * n - 2]]
    while stack:
        c = stack.pop()
        if isinstance(c, tuple):
            stack.append(c[0])
            stack.append(c[1])
        else:
            lengths[c] += 1
    return lengths
