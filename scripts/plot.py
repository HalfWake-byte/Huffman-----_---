"""【模块 D】实验图表生成脚本。

读取 results/experiments/*.tsv，在 docs/figures/ 下生成 7 张 300 DPI 高清对比图，
可直接插入课程报告与答辩 PPT。

用法（在 huffman-tool 目录下）：
    python scripts/plot.py
"""

import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP_DIR = os.path.join(ROOT, "results", "experiments")
FIG_DIR = os.path.join(ROOT, "docs", "figures")

# 配置中文字体回退（Windows 微软雅黑/黑体 + Linux/macOS 常见中文字体）
plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "DejaVu Sans"
]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150
plt.rcParams["savefig.dpi"] = 300

COLORS = ["#2563EB", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#06B6D4"]


def read_tsv(name):
    path = os.path.join(EXP_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    path = os.path.join(FIG_DIR, name)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"  -> {os.path.relpath(path, ROOT)}")


def short_label(fname: str) -> str:
    return (fname.replace("medium_1MiB_", "1M-")
                 .replace("large_5MiB_", "5M-")
                 .replace(".bin", "")
                 .replace(".txt", ""))


# ---------------------------------------------------------------- 图 1：压缩率与理论熵下界对比
def plot_compression():
    e2 = [r for r in read_tsv("e2_compression.tsv") if r["file"] != "demo_input.txt"]
    e11 = {(r["file"], r["mode"]): r for r in read_tsv("e11_pair.tsv")}

    files = [r["file"] for r in e2]
    labels = [short_label(f) for f in files]
    entropy_pct = [float(r["entropy_bound_bytes"]) / int(r["input_bytes"]) * 100 for r in e2]
    huf_byte_pct = [float(r["ratio_percent"]) for r in e2]
    huf_pair_pct = [float(e11[(f, "pair,L16")]["ratio_percent"]) for f in files]

    x = np.arange(len(files))
    w = 0.25
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    b1 = ax.bar(x - w, entropy_pct, w, label="单字节香农熵理论下界 (H/8)", color="#94A3B8")
    b2 = ax.bar(x, huf_byte_pct, w, label="单字节 Huffman（实际含头）", color=COLORS[0])
    b3 = ax.bar(x + w, huf_pair_pct, w, label="双字节限长 Huffman (pair, L=16)", color=COLORS[1])

    ax.axhline(100, color="#DC2626", linestyle="--", linewidth=1, label="原文件大小 (100%)")
    ax.set_ylabel("占原文件大小比例 (%)")
    ax.set_title("不同分布与规模下的压缩率对比（越低越好）")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 142)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.legend(loc="upper left", ncol=2, fontsize=9)

    for bars in (b1, b2, b3):
        for bar in bars:
            v = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, v + 1.2, f"{v:.1f}%",
                    ha="center", va="bottom", fontsize=7.5)
    save(fig, "fig1_compression_ratio.png")


# ---------------------------------------------------------------- 图 2：三类数据的频数分布与码长
def plot_distributions():
    items = [
        ("e3_dist_large_5MiB_skewed", "5MiB Skewed（偏斜分布，σ=16）"),
        ("e3_dist_large_5MiB_logs", "5MiB Logs（模拟日志，σ=53）"),
        ("e3_dist_large_5MiB_uniform", "5MiB Uniform（均匀分布，σ=256）"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.2))
    for col, (stem, title) in enumerate(items):
        rows = [r for r in read_tsv(f"{stem}.tsv") if int(r["frequency"]) > 0]
        rows.sort(key=lambda r: int(r["frequency"]), reverse=True)
        ranks = np.arange(1, len(rows) + 1)
        freqs = [int(r["frequency"]) / 1e4 for r in rows]
        lens = [int(r["code_len"]) for r in rows]

        ax_top = axes[0, col]
        ax_top.bar(ranks, freqs, width=1.0, color=COLORS[0], alpha=0.85)
        ax_top.set_title(title, fontsize=10.5)
        ax_top.set_xlabel("符号按出现频数排名")
        if col == 0:
            ax_top.set_ylabel("出现次数 (×10⁴)")
        ax_top.grid(axis="y", linestyle=":", alpha=0.5)

        ax_bot = axes[1, col]
        ax_bot.plot(ranks, lens, color=COLORS[3], marker="o" if len(rows) <= 60 else None,
                    markersize=3, linewidth=1.6)
        ax_bot.set_xlabel("符号按出现频数排名")
        if col == 0:
            ax_bot.set_ylabel("Huffman 码长 (bits)")
        ax_bot.set_ylim(0, 10.5)
        ax_bot.axhline(8, color="#64748B", linestyle="--", linewidth=0.9, label="定长 8 bits")
        ax_bot.grid(axis="y", linestyle=":", alpha=0.5)
        if col == 2:
            ax_bot.legend(loc="lower right", fontsize=8.5)
    save(fig, "fig2_distributions.png")


# ---------------------------------------------------------------- 图 3：分阶段耗时拆解
def plot_stage_timing():
    rows = [r for r in read_tsv("e4_timing.tsv") if r["file"].startswith("large_5MiB")]
    labels = [short_label(r["file"]) for r in rows]
    x = np.arange(len(rows))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))

    enc_stages = [
        ("read", "读文件 I/O", "#94A3B8"),
        ("count", "频数统计", COLORS[1]),
        ("build", "贪心建树+码表", COLORS[3]),
        ("encode", "生成位流", COLORS[0]),
        ("pack_write", "打包与写文件", COLORS[2]),
    ]
    bottom = np.zeros(len(rows))
    for key, label, color in enc_stages:
        if key == "build":
            vals = np.array([float(r["build"]) + float(r["canonical"]) for r in rows])
        elif key == "pack_write":
            vals = np.array([float(r["pack"]) + float(r["write"]) for r in rows])
        else:
            vals = np.array([float(r[key]) for r in rows])
        ax1.bar(x, vals, 0.5, bottom=bottom, label=label, color=color)
        bottom += vals
    for i, tot in enumerate(bottom):
        ax1.text(i, tot + 0.015, f"{tot:.2f}s", ha="center", va="bottom", fontsize=8.5)
    ax1.set_xticks(x); ax1.set_xticklabels(labels)
    ax1.set_ylabel("耗时 (秒)")
    ax1.set_title("5 MiB 压缩各阶段耗时拆解（建树 < 1 ms）")
    ax1.set_ylim(0, max(bottom) * 1.52)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(fontsize=8.5, loc="upper right", ncol=2)

    dec_stages = [
        ("d_read", "读压缩文件", "#94A3B8"),
        ("d_decode", "多符号查表解码+CRC", COLORS[0]),
        ("d_write", "写还原文件", COLORS[2]),
    ]
    bottom = np.zeros(len(rows))
    for key, label, color in dec_stages:
        vals = np.array([float(r[key]) for r in rows])
        ax2.bar(x, vals, 0.5, bottom=bottom, label=label, color=color)
        bottom += vals
    for i, tot in enumerate(bottom):
        ax2.text(i, tot + 0.03, f"{tot:.2f}s", ha="center", va="bottom", fontsize=8.5)
    ax2.set_xticks(x); ax2.set_xticklabels(labels)
    ax2.set_ylabel("耗时 (秒)")
    ax2.set_title("5 MiB 解压各阶段耗时拆解")
    ax2.set_ylim(0, max(bottom) * 1.18)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    ax2.legend(fontsize=8.5)

    save(fig, "fig3_stage_timing.png")


# ---------------------------------------------------------------- 图 4：可扩展性 O(N) 曲线
def plot_scaling():
    rows = read_tsv("e5_scaling.tsv")
    kinds = [("skewed", "Skewed（偏斜）", COLORS[1], "o"),
             ("logs", "Logs（日志）", COLORS[0], "s"),
             ("uniform", "Uniform（均匀）", COLORS[3], "^")]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.2))
    for kind, label, color, marker in kinds:
        sub = sorted([r for r in rows if r["kind"] == kind], key=lambda r: int(r["MiB"]))
        xs = [int(r["MiB"]) for r in sub]
        ax1.plot(xs, [float(r["encode_s"]) for r in sub], marker=marker, color=color, linewidth=2, label=label)
        ax2.plot(xs, [float(r["decode_s"]) for r in sub], marker=marker, color=color, linewidth=2, label=label)
    for ax, title in [(ax1, "压缩耗时随数据规模线性增长 O(N)"),
                      (ax2, "解压耗时随数据规模线性增长 O(N)")]:
        ax.set_xlabel("输入文件规模 (MiB)")
        ax.set_ylabel("耗时 (秒)")
        ax.set_title(title)
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend()
    save(fig, "fig4_scaling.png")


# ---------------------------------------------------------------- 图 5：不同实现版本速度对比
def plot_variants():
    rows = [r for r in read_tsv("e6_variants.tsv") if r["file"] == "large_5MiB_logs.txt"]
    by = {(r["stage"], r["method"]): float(r["seconds"]) for r in rows}

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.0))

    # 子图 1：建树三种方法（单位：微秒）
    ax = axes[0]
    m1 = [("minheap", "手写最小堆"), ("heapq", "标准库 heapq"), ("twoqueue", "双队列法 O(σ)")]
    vals = [by[("build", k)] * 1e6 for k, _ in m1]
    bars = ax.bar([n for _, n in m1], vals, color=[COLORS[0], COLORS[1], COLORS[2]], width=0.52)
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() * 1.02, f"{b.get_height():.1f} μs",
                ha="center", va="bottom", fontsize=8.5)
    ax.set_ylabel("单次建树耗时 (微秒 μs)")
    ax.set_title("建树方法对比 (σ=53)")
    ax.set_ylim(0, max(vals) * 1.22)
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    # 子图 2：位流编码方法
    ax = axes[1]
    m2 = [("bitwise", "逐位缓冲\n(BitWriter)"), ("join", "表驱动拼接\n(join+int)")]
    vals = [by[("encode", k)] for k, _ in m2]
    bars = ax.bar([n for _, n in m2], vals, color=[COLORS[3], COLORS[0]], width=0.45)
    speedup = vals[0] / vals[1] if vals[1] > 0 else 1.0
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() * 1.02, f"{b.get_height():.2f}s",
                ha="center", va="bottom", fontsize=8.5)
    ax.set_ylabel("5 MiB Logs 编码耗时 (秒)")
    ax.set_title(f"编码方法对比（提速 {speedup:.1f}×）")
    ax.set_ylim(0, max(vals) * 1.22)
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    # 子图 3：解码三种方法
    ax = axes[2]
    m3 = [("tree", "逐位走树\nO(B)"), ("table", "单符号查表\nO(N)"), ("multi", "多符号查表\n(主实现)")]
    vals = [by[("decode", k)] for k, _ in m3]
    bars = ax.bar([n for _, n in m3], vals, color=[COLORS[3], COLORS[2], COLORS[1]], width=0.52)
    sp = vals[0] / vals[2] if vals[2] > 0 else 1.0
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() * 1.02, f"{b.get_height():.2f}s",
                ha="center", va="bottom", fontsize=8.5)
    ax.set_ylabel("5 MiB Logs 解码耗时 (秒)")
    ax.set_title(f"解码方法对比（提速 {sp:.1f}×）")
    ax.set_ylim(0, max(vals) * 1.22)
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    save(fig, "fig5_variants.png")


# ---------------------------------------------------------------- 图 6：与通用压缩工具对比
def plot_baselines():
    rows = [r for r in read_tsv("e8_baselines.tsv") if r["file"].startswith("large_5MiB")]
    files = ["large_5MiB_skewed.bin", "large_5MiB_logs.txt", "large_5MiB_uniform.bin"]
    methods = [
        ("huffman(byte)", "Huffman(单字节)"),
        ("huffman(pair,L16)", "Huffman(双字节,L16)"),
        ("zlib-9(gzip)", "zlib-9 (LZ77+Huf)"),
        ("bz2-9", "bzip2-9 (BWT+Huf)"),
        ("lzma-6(xz)", "lzma-6 (LZMA)"),
    ]
    by = {(r["file"], r["method"]): float(r["ratio_percent"]) for r in rows}

    x = np.arange(len(files))
    w = 0.15
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    for i, (m, label) in enumerate(methods):
        vals = [by[(f, m)] for f in files]
        bars = ax.bar(x + (i - 2) * w, vals, w, label=label, color=COLORS[i])
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.1f}",
                    ha="center", va="bottom", fontsize=7)
    ax.axhline(100, color="#DC2626", linestyle="--", linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(["5MiB Skewed（独立偏斜字节）", "5MiB Logs（重复结构化文本）", "5MiB Uniform（均匀随机字节）"])
    ax.set_ylabel("压缩后占原文件比例 (%)")
    ax.set_title("本项目 Huffman 与主流通用压缩工具压缩率对比")
    ax.set_ylim(0, 120)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.legend(ncol=3, fontsize=8.5, loc="upper left")
    save(fig, "fig6_baselines.png")


# ---------------------------------------------------------------- 图 7：两项拓展实验分析
def plot_extensions():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.3))

    # 左图：E10 限长 Huffman 在斐波那契分布与 logs 上的额外位数比例
    e10 = read_tsv("e10_limited.tsv")
    for fname, label, color, marker in [
        ("fibonacci_24sym", "斐波那契极端分布 (24 符号, 原最长 23)", COLORS[3], "o"),
        ("medium_1MiB_logs.txt", "1MiB Logs (53 符号, 原最长 9)", COLORS[0], "s"),
    ]:
        sub = [r for r in e10 if r["file"] == fname and r["max_len_limit"] != "unlimited"]
        sub.sort(key=lambda r: int(r["max_len_limit"]))
        xs = [int(r["max_len_limit"]) for r in sub]
        ys = [float(r["extra_bits_percent"]) for r in sub]
        ax1.plot(xs, ys, marker=marker, color=color, linewidth=1.8, label=label)
    ax1.axvline(16, color="#10B981", linestyle="--", linewidth=1.1, label="查表阈值 L=16 (65536项)")
    ax1.set_xlabel("最大码长限制 L (Package-Merge)")
    ax1.set_ylabel("相对不限长最优编码增加的位数 (%)")
    ax1.set_title("拓展 1：限长 Huffman 的码长限制与压缩率损耗")
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(fontsize=8)

    # 右图：E11 双字节 Huffman 在 5MiB 数据上的头部与负载构成（占原大小 %）
    e11 = [r for r in read_tsv("e11_pair.tsv") if r["file"] in ("large_5MiB_logs.txt", "large_5MiB_uniform.bin")]
    cats = []
    payload_pct = []
    header_pct = []
    for f in ("large_5MiB_logs.txt", "large_5MiB_uniform.bin"):
        for mode in ("byte", "pair", "pair,L16"):
            r = next(x for x in e11 if x["file"] == f and x["mode"] == mode)
            n = 5 * 2 ** 20
            cats.append(f"{short_label(f)}\n{mode}")
            payload_pct.append(int(r["payload_bytes"]) / n * 100)
            header_pct.append(int(r["header_bytes"]) / n * 100)
    x = np.arange(len(cats))
    ax2.bar(x, payload_pct, 0.52, label="编码位流 payload (%)", color=COLORS[0])
    ax2.bar(x, header_pct, 0.52, bottom=payload_pct, label="文件头码表开销 (%)", color=COLORS[2])
    for i, (p, h) in enumerate(zip(payload_pct, header_pct)):
        ax2.text(i, p + h + 1.2, f"{p + h:.1f}%", ha="center", va="bottom", fontsize=8)
    ax2.axhline(100, color="#DC2626", linestyle="--", linewidth=0.9)
    ax2.set_xticks(x); ax2.set_xticklabels(cats, fontsize=8)
    ax2.set_ylabel("占原文件比例 (%)")
    ax2.set_title("拓展 2：双字节符号对 Logs 显著增效 vs Uniform 头部膨胀")
    ax2.set_ylim(0, 120)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    ax2.legend(fontsize=8.5)

    save(fig, "fig7_extensions.png")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("生成实验图表...")
    plot_compression()
    plot_distributions()
    plot_stage_timing()
    plot_scaling()
    plot_variants()
    plot_baselines()
    plot_extensions()
    print("全部图表已生成至 docs/figures/")


if __name__ == "__main__":
    main()
