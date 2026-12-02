"""【模块 A】贪心构造 Huffman 树，并求出每个符号的码长。

贪心策略：每次从当前所有节点中取出频数最小的两个 x、y，合并成一个新节点，
新节点频数为 f(x)+f(y)，放回去；重复直到只剩一个节点（即根）。

提供三种实现（结果的总编码位数相同，供实验对比）：
    build_tree_minheap  : 使用本项目手写的 MinHeap（主实现）
    build_tree_heapq    : 使用 Python 标准库 heapq（对照组）
    build_tree_twoqueue : "双队列法"：叶子先按频数排序，再用两个 FIFO 队列，
                          合并阶段 O(σ)（σ 为不同符号数）

码长 = 叶子在树中的深度。总编码位数 = Σ freq[s] * len[s]
     = 所有内部节点（合并产生的节点）的频数之和（每次合并，其下所有叶子的码长都 +1）。
"""

import heapq
from collections import deque
from typing import List, Optional, Tuple


class Node:
    """Huffman 树节点。叶子：sym 为符号；内部节点：sym 为 None。"""

    __slots__ = ("freq", "sym", "left", "right")

    def __init__(self, freq: int, sym: Optional[int] = None,
                 left: "Node" = None, right: "Node" = None):
        self.freq = freq
        self.sym = sym
        self.left = left
        self.right = right

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None


def _leaves(freq: List[int]) -> List[Node]:
    return [Node(f, s) for s, f in enumerate(freq) if f > 0]


def _single(leaves: List[Node]) -> Optional[Node]:
    """处理退化情况：空输入返回 None；只有一种符号时，人为加一层，使其码长为 1。"""
    if not leaves:
        return None
    if len(leaves) == 1:
        return Node(leaves[0].freq, None, leaves[0], None)
    return False  # 表示不是退化情况


def build_tree_minheap(freq: List[int]) -> Optional[Node]:
    """主实现：手写最小堆。时间 O(σ log σ)。"""
    from .minheap import MinHeap

    leaves = _leaves(freq)
    special = _single(leaves)
    if special is not False:
        return special
    # key = (频数, 序号)。叶子序号 = 符号值，内部节点序号从 alphabet_size 开始递增，
    # 平局时先取叶子、再取先产生的内部节点，保证结果确定。
    heap = MinHeap([((n.freq, n.sym), n) for n in leaves])
    counter = len(freq)
    while len(heap) > 1:
        (fx, _), x = heap.pop()
        (fy, _), y = heap.pop()
        z = Node(fx + fy, None, x, y)
        heap.push((z.freq, counter), z)
        counter += 1
    return heap.pop()[1]


def build_tree_heapq(freq: List[int]) -> Optional[Node]:
    """对照组：标准库 heapq（C 实现）。"""
    leaves = _leaves(freq)
    special = _single(leaves)
    if special is not False:
        return special
    heap = [(n.freq, n.sym, n) for n in leaves]
    heapq.heapify(heap)
    counter = len(freq)
    while len(heap) > 1:
        fx, _, x = heapq.heappop(heap)
        fy, _, y = heapq.heappop(heap)
        heapq.heappush(heap, (fx + fy, counter, Node(fx + fy, None, x, y)))
        counter += 1
    return heap[0][2]


def build_tree_twoqueue(freq: List[int]) -> Optional[Node]:
    """双队列法：
    1) 叶子按 (频数, 符号) 排序放入队列 Q1；
    2) Q2 存放合并产生的节点。由于每次合并的结果不小于上一次合并的结果，
       Q2 天然有序（单调不减），因此最小值一定在 Q1 或 Q2 的队头；
    3) 每次从两队队头取较小者，取两次，合并后追加到 Q2 末尾。
    排序 O(σ log σ)，合并阶段 O(σ)。
    """
    leaves = _leaves(freq)
    special = _single(leaves)
    if special is not False:
        return special
    q1 = deque(sorted(leaves, key=lambda n: (n.freq, n.sym)))
    q2: deque = deque()

    def take() -> Node:
        if not q2 or (q1 and q1[0].freq <= q2[0].freq):  # 平局优先取叶子
            return q1.popleft()
        return q2.popleft()

    while len(q1) + len(q2) > 1:
        x = take()
        y = take()
        q2.append(Node(x.freq + y.freq, None, x, y))
    return (q1 or q2)[0]


BUILDERS = {
    "minheap": build_tree_minheap,
    "heapq": build_tree_heapq,
    "twoqueue": build_tree_twoqueue,
}


def code_lengths(root: Optional[Node], alphabet_size: int = 256) -> List[int]:
    """用显式栈遍历树（避免深树递归溢出），叶子深度即码长。未出现的符号码长为 0。"""
    lengths = [0] * alphabet_size
    if root is None:
        return lengths
    stack: List[Tuple[Node, int]] = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if node.is_leaf():
            lengths[node.sym] = max(depth, 1)
        else:
            if node.left is not None:
                stack.append((node.left, depth + 1))
            if node.right is not None:
                stack.append((node.right, depth + 1))
    return lengths


def internal_weight_sum(root: Optional[Node]) -> int:
    """所有内部节点频数之和 = 最优总编码位数（用于交叉验证）。"""
    if root is None:
        return 0
    total = 0
    stack = [root]
    while stack:
        n = stack.pop()
        if not n.is_leaf():
            total += n.freq
            if n.left is not None:
                stack.append(n.left)
            if n.right is not None:
                stack.append(n.right)
    return total


def huffman_lengths(freq: List[int], builder: str = "minheap") -> List[int]:
    """便捷函数：频数表 -> 码长表。"""
    return code_lengths(BUILDERS[builder](freq), len(freq))
