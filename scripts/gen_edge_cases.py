"""【模块 C】边界测试样例生成脚本。

在 data_gen/edge_cases/ 下生成 9 类边界输入文件（空文件、单字节、单一重复字节、
全部 256 种字节、二进制特殊字符、斐波那契频数等），供人工或命令行逐一检验。
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from test_roundtrip import EDGE_CASES  # noqa: E402


def main():
    out_dir = os.path.join(ROOT, "data_gen", "edge_cases")
    os.makedirs(out_dir, exist_ok=True)
    for name, content in EDGE_CASES.items():
        path = os.path.join(out_dir, f"{name}.bin")
        with open(path, "wb") as f:
            f.write(content)
        print(f"已生成 {os.path.relpath(path, ROOT)} ({len(content)} 字节)")


if __name__ == "__main__":
    main()
