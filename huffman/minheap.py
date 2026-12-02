"""【模块 A】手写最小堆（二叉堆，数组实现）。

Huffman 贪心算法每一步都要"取出频数最小的两个节点"，最小堆正好支持：
    push : 插入元素，上浮（sift up）      O(log n)
    pop  : 取出最小元素，下沉（sift down） O(log n)
    heapify : 自底向上建堆                O(n)

数组下标关系（从 0 开始）：
    父节点 parent(i) = (i - 1) // 2
    左孩子 left(i)   = 2i + 1
    右孩子 right(i)  = 2i + 2
堆性质：每个节点的键 <= 其孩子的键，所以堆顶 a[0] 就是最小值。

元素是 (key, item) 二元组，只比较 key。key 通常为 (频数, 序号)，
序号用来在频数相同时打破平局，保证每次运行结果确定、可复现。
"""

from typing import Any, List, Tuple


class MinHeap:
    def __init__(self, items: List[Tuple[Any, Any]] = None):
        self._a: List[Tuple[Any, Any]] = list(items) if items else []
        if self._a:
            self._heapify()

    def __len__(self) -> int:
        return len(self._a)

    def peek(self) -> Tuple[Any, Any]:
        if not self._a:
            raise IndexError("peek from empty heap")
        return self._a[0]

    def push(self, key: Any, item: Any) -> None:
        """把新元素放到数组末尾，然后不断与父节点比较、上浮。"""
        a = self._a
        a.append((key, item))
        i = len(a) - 1
        while i > 0:
            p = (i - 1) // 2
            if a[i][0] < a[p][0]:
                a[i], a[p] = a[p], a[i]
                i = p
            else:
                break

    def pop(self) -> Tuple[Any, Any]:
        """取出堆顶；把末尾元素移到堆顶，再下沉恢复堆性质。"""
        a = self._a
        if not a:
            raise IndexError("pop from empty heap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top

    def _sift_down(self, i: int) -> None:
        a = self._a
        n = len(a)
        while True:
            l = 2 * i + 1
            r = l + 1
            smallest = i
            if l < n and a[l][0] < a[smallest][0]:
                smallest = l
            if r < n and a[r][0] < a[smallest][0]:
                smallest = r
            if smallest == i:
                return
            a[i], a[smallest] = a[smallest], a[i]
            i = smallest

    def _heapify(self) -> None:
        """从最后一个非叶子节点开始依次下沉。总代价 O(n)：
        高度为 h 的节点最多 n/2^(h+1) 个，每个下沉 O(h)，求和 Σ h·n/2^(h+1) = O(n)。"""
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)
