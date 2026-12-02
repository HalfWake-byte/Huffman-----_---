"""【模块 D】可扩展性测试数据生成脚本（10 / 20 / 50 MiB）。"""

import argparse
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "student_data", "04_huffman")
GEN = os.path.join(ROOT, "data_gen")


def main():
    ap = argparse.ArgumentParser(description="生成大规模测试数据（保持原数据字节分布）")
    ap.add_argument("--sizes", type=int, nargs="+", default=[10, 20], help="目标大小（MiB）")
    args = ap.parse_args()
    os.makedirs(GEN, exist_ok=True)
    for suffix in ("skewed.bin", "uniform.bin", "logs.txt"):
        src = open(os.path.join(DATA, f"large_5MiB_{suffix}"), "rb").read()
        for mib in args.sizes:
            target = mib * 2 ** 20
            dst = os.path.join(GEN, f"scaled_{mib}MiB_{suffix}")
            data = (src * (target // len(src) + 1))[:target]
            with open(dst, "wb") as f:
                f.write(data)
            print(f"已生成 {os.path.relpath(dst, ROOT)} ({target} 字节)")


if __name__ == "__main__":
    main()
