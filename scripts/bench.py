"""【模块 D】实验脚本：一键运行全部实验，结果写入 results/experiments/*.tsv

用法（在 huffman-tool 目录下）：
    python scripts/bench.py            # 完整实验（约 5~10 分钟）
    python scripts/bench.py --quick    # 快速版（重复 1 次、不含 20 MiB）

实验列表：
    E1 正确性            e1_correctness.tsv
    E2 压缩效果          e2_compression.tsv
    E3 频数/码长分布     e3_dist_<file>.tsv
    E4 分阶段耗时        e4_timing.tsv
    E5 可扩展性          e5_scaling.tsv
    E6 不同实现对比      e6_variants.tsv
    E7 文件头格式对比    e7_header.tsv
    E8 与通用压缩器对比  e8_baselines.tsv
    E9 内存占用          e9_memory.tsv
    E10 限长 Huffman     e10_limited.tsv   （拓展 1）
    E11 双字节 Huffman   e11_pair.tsv      （拓展 2）
"""

import argparse
import bz2
import gc
import lzma
import os
import platform
import statistics
import sys
import time
import tracemalloc
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from huffman import decoder, encoder                                  # noqa: E402
from huffman.canonical import canonical_codes, is_prefix_free, kraft_sum  # noqa: E402
from huffman.freq import count_freq_counter, count_freq_loop          # noqa: E402
from huffman.report import entropy_bits_per_symbol                    # noqa: E402
from huffman.tree import BUILDERS, code_lengths, internal_weight_sum  # noqa: E402

DATA = os.path.join(ROOT, "student_data", "04_huffman")
GEN = os.path.join(ROOT, "data_gen")
OUT = os.path.join(ROOT, "results", "experiments")

FILES = ["demo_input.txt",
         "medium_1MiB_skewed.bin", "medium_1MiB_uniform.bin", "medium_1MiB_logs.txt",
         "large_5MiB_skewed.bin", "large_5MiB_uniform.bin", "large_5MiB_logs.txt"]
BIG = FILES[1:]


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tsv(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join(_fmt(x) for x in r) + "\n")
    print(f"  -> {os.path.relpath(path, ROOT)}")


def _fmt(x):
    if isinstance(x, float):
        return f"{x:.6g}"
    if isinstance(x, bool):
        return "true" if x else "false"
    return str(x)


def timeit(fn, repeat):
    """运行 repeat 次取中位数（先热身一次）。返回 (中位数秒, 最后一次结果)。"""
    res = fn()
    ts = []
    for _ in range(repeat):
        gc.collect()
        t = time.perf_counter()
        res = fn()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts), res


# ------------------------------------------------------------------ E1
def e1_correctness():
    print("[E1] 正确性")
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from test_roundtrip import EDGE_CASES
    cases = [(f, read(os.path.join(DATA, f))) for f in FILES] + \
            [(f"edge:{k}", v) for k, v in EDGE_CASES.items()]
    rows = []
    for name, data in cases:
        freq = count_freq_counter(data)
        root = BUILDERS["minheap"](freq)
        lengths = code_lengths(root)
        codes = canonical_codes(lengths)
        r = encoder.encode(data)
        ok = all(decoder.decode(r.blob, m)[0] == data for m in ("multi", "table", "tree"))
        ks = kraft_sum(lengths)
        rows.append([name, len(data), r.distinct_symbols, r.payload_bits,
                     internal_weight_sum(root) == r.payload_bits,
                     is_prefix_free(codes, lengths), str(ks), ok])
    write_tsv("e1_correctness.tsv",
              ["file", "input_bytes", "distinct_symbols", "payload_bits", "bits_eq_merge_sum",
               "prefix_free", "kraft_sum", "roundtrip_all_decoders"], rows)


# ------------------------------------------------------------------ E2 / E3
def e2_compression():
    print("[E2] 压缩效果 / [E3] 分布")
    rows = []
    for f in FILES:
        data = read(os.path.join(DATA, f))
        r = encoder.encode(data)
        n = len(data)
        h = entropy_bits_per_symbol(r.freq)
        rows.append([f, n, r.distinct_symbols, h, h * n / 8, r.payload_bits / n, r.payload_bits,
                     r.payload_bytes, r.header_size, len(r.blob), len(r.blob) / n * 100,
                     max(r.lengths), min(l for l in r.lengths if l)])
        if f != "demo_input.txt":
            write_tsv(f"e3_dist_{f.split('.')[0]}.tsv", ["byte", "frequency", "code_len"],
                      [[s, r.freq[s], r.lengths[s]] for s in range(256)])
    write_tsv("e2_compression.tsv",
              ["file", "input_bytes", "distinct_symbols", "entropy_bits", "entropy_bound_bytes",
               "avg_code_len", "payload_bits", "payload_bytes", "header_bytes", "compressed_bytes",
               "ratio_percent", "max_len", "min_len"], rows)


# ------------------------------------------------------------------ E4
def e4_timing(repeat):
    print("[E4] 分阶段耗时")
    rows = []
    tmp = os.path.join(GEN, "_tmp.bin")
    os.makedirs(GEN, exist_ok=True)
    for f in BIG:
        path = os.path.join(DATA, f)
        acc = {k: [] for k in ["read", "count", "build", "canonical", "encode", "pack", "write",
                               "d_read", "d_decode", "d_write"]}
        for _ in range(repeat):
            gc.collect()
            t = time.perf_counter(); data = read(path); acc["read"].append(time.perf_counter() - t)
            r = encoder.encode(data)
            for k in ["count", "build", "canonical", "encode", "pack"]:
                acc[k].append(r.timings[k])
            t = time.perf_counter()
            with open(tmp, "wb") as fo:
                fo.write(r.blob)
            acc["write"].append(time.perf_counter() - t)
            t = time.perf_counter(); blob = read(tmp); acc["d_read"].append(time.perf_counter() - t)
            t = time.perf_counter(); out, _ = decoder.decode(blob); acc["d_decode"].append(time.perf_counter() - t)
            t = time.perf_counter()
            with open(tmp, "wb") as fo:
                fo.write(out)
            acc["d_write"].append(time.perf_counter() - t)
            assert out == data
        med = {k: statistics.median(v) for k, v in acc.items()}
        enc_total = sum(med[k] for k in ["read", "count", "build", "canonical", "encode", "pack", "write"])
        dec_total = med["d_read"] + med["d_decode"] + med["d_write"]
        mib = len(data) / 2 ** 20
        rows.append([f, len(data)] + [med[k] for k in acc] +
                    [enc_total, dec_total, mib / enc_total, mib / dec_total])
    os.remove(tmp)
    write_tsv("e4_timing.tsv",
              ["file", "input_bytes", "read", "count", "build", "canonical", "encode", "pack", "write",
               "d_read", "d_decode", "d_write", "encode_total", "decode_total",
               "encode_MiB_per_s", "decode_MiB_per_s"], rows)


# ------------------------------------------------------------------ E5
def make_scaled(kind, mib):
    """通过重复拼接 5 MiB 原始文件生成更大规模的数据（字节分布不变）。"""
    src = read(os.path.join(DATA, f"large_5MiB_{kind}"))
    os.makedirs(GEN, exist_ok=True)
    path = os.path.join(GEN, f"scaled_{mib}MiB_{kind}")
    target = mib * 2 ** 20
    if not os.path.exists(path) or os.path.getsize(path) != target:
        data = (src * (target // len(src) + 1))[:target]
        with open(path, "wb") as f:
            f.write(data)
    return path


def e5_scaling(repeat, sizes):
    print("[E5] 可扩展性")
    rows = []
    kinds = {"skewed": "skewed.bin", "uniform": "uniform.bin", "logs": "logs.txt"}
    for kind, suffix in kinds.items():
        for mib in sizes:
            if mib == 1:
                path = os.path.join(DATA, f"medium_1MiB_{suffix}")
            elif mib == 5:
                path = os.path.join(DATA, f"large_5MiB_{suffix}")
            else:
                path = make_scaled(suffix, mib)
            data = read(path)
            te, r = timeit(lambda: encoder.encode(data), repeat)
            td, out = timeit(lambda: decoder.decode(r.blob), repeat)
            assert out[0] == data
            rows.append([kind, mib, len(data), te, td, mib / te, mib / td])
            print(f"    {kind:8s} {mib:3d} MiB  enc {te:.2f}s  dec {td:.2f}s")
    write_tsv("e5_scaling.tsv", ["kind", "MiB", "input_bytes", "encode_s", "decode_s",
                                 "encode_MiB_per_s", "decode_MiB_per_s"], rows)


# ------------------------------------------------------------------ E6
def e6_variants(repeat):
    print("[E6] 不同实现对比")
    rows = []
    for f in ["large_5MiB_logs.txt", "large_5MiB_skewed.bin"]:
        data = read(os.path.join(DATA, f))
        freq = count_freq_counter(data)
        t, _ = timeit(lambda: count_freq_loop(data), repeat); rows.append([f, "count", "loop", t])
        t, _ = timeit(lambda: count_freq_counter(data), repeat); rows.append([f, "count", "counter", t])
        for b in BUILDERS:          # 建树太快，单次计时不准：每次计时运行 200 次取平均
            t, _ = timeit(lambda: [BUILDERS[b](freq) for _ in range(200)], repeat)
            rows.append([f, "build", b, t / 200])
        lengths = code_lengths(BUILDERS["minheap"](freq))
        codes = canonical_codes(lengths)
        for m in encoder.ENCODERS:
            t, _ = timeit(lambda: encoder.ENCODERS[m](data, codes, lengths), repeat)
            rows.append([f, "encode", m, t])
        blob = encoder.encode(data).blob
        for m in ["tree", "table", "multi"]:
            rep = 1 if m == "tree" else repeat
            t, out = timeit(lambda: decoder.decode(blob, m), rep)
            assert out[0] == data
            rows.append([f, "decode", m, t])
        print(f"    {f} done")
    write_tsv("e6_variants.tsv", ["file", "stage", "method", "seconds"], rows)


# ------------------------------------------------------------------ E7
def e7_header():
    print("[E7] 文件头格式对比")
    rows = []
    for f in ["demo_input.txt", "medium_1MiB_skewed.bin", "medium_1MiB_logs.txt", "medium_1MiB_uniform.bin"]:
        data = read(os.path.join(DATA, f))
        k = sum(1 for x in count_freq_counter(data) if x)
        fixed = 25   # 固定字段
        rows.append([f, k, fixed + 256 * 4, fixed + 256, fixed + 2 * k])
    write_tsv("e7_header.tsv", ["file", "distinct_symbols", "A_freq_table_256x4B",
                                "B_len_table_256x1B", "C_sparse_pairs_2kB_used"], rows)


# ------------------------------------------------------------------ E8
def e8_baselines(repeat):
    print("[E8] 与通用压缩器对比")
    rows = []
    methods = {
        "huffman(byte)": (lambda d: encoder.encode(d).blob, lambda b: decoder.decode(b)[0]),
        "huffman(pair,L16)": (lambda d: encoder.encode(d, width=2, max_len=16).blob, lambda b: decoder.decode(b)[0]),
        "zlib-9(gzip)": (lambda d: zlib.compress(d, 9), zlib.decompress),
        "bz2-9": (lambda d: bz2.compress(d, 9), bz2.decompress),
        "lzma-6(xz)": (lambda d: lzma.compress(d, preset=6), lzma.decompress),
    }
    for f in BIG:
        data = read(os.path.join(DATA, f))
        for name, (c, d) in methods.items():
            rep = repeat if f.startswith("medium") else 1
            tc, blob = timeit(lambda: c(data), rep)
            td, out = timeit(lambda: d(blob), rep)
            assert out == data
            rows.append([f, name, len(blob), len(blob) / len(data) * 100, tc, td])
        print(f"    {f} done")
    write_tsv("e8_baselines.tsv", ["file", "method", "compressed_bytes", "ratio_percent",
                                   "compress_s", "decompress_s"], rows)


# ------------------------------------------------------------------ E9
def e9_memory():
    print("[E9] 内存占用（tracemalloc 峰值，不含输入数据本身）")
    rows = []
    for f in BIG:
        data = read(os.path.join(DATA, f))
        gc.collect(); tracemalloc.start()
        r = encoder.encode(data)
        _, peak_e = tracemalloc.get_traced_memory(); tracemalloc.stop()
        gc.collect(); tracemalloc.start()
        decoder.decode(r.blob)
        _, peak_d = tracemalloc.get_traced_memory(); tracemalloc.stop()
        rows.append([f, len(data), peak_e, peak_d, peak_e / len(data), peak_d / len(data)])
    write_tsv("e9_memory.tsv", ["file", "input_bytes", "encode_peak_bytes", "decode_peak_bytes",
                                "encode_peak_per_input_byte", "decode_peak_per_input_byte"], rows)


# ------------------------------------------------------------------ E10
def e10_limited(repeat):
    print("[E10] 限长 Huffman（拓展 1）")
    rows = []
    fib = [1, 1]
    while len(fib) < 24:
        fib.append(fib[-1] + fib[-2])
    fib_data = b"".join(bytes([i]) * x for i, x in enumerate(fib))   # 极端分布：普通 Huffman 码长 23
    datasets = [("medium_1MiB_logs.txt", read(os.path.join(DATA, "medium_1MiB_logs.txt"))),
                ("medium_1MiB_skewed.bin", read(os.path.join(DATA, "medium_1MiB_skewed.bin"))),
                ("fibonacci_24sym", fib_data)]
    for name, data in datasets:
        base = encoder.encode(data)
        mx = max(base.lengths)
        k = sum(1 for x in base.freq if x)
        lo = max(1, (k - 1).bit_length())
        for L in list(range(lo, mx + 1)) + [0]:
            r = encoder.encode(data, max_len=L)
            td, out = timeit(lambda: decoder.decode(r.blob), repeat)
            assert out[0] == data
            m = max(r.lengths)
            dinfo = out[1]
            rows.append([name, "unlimited" if L == 0 else L, m, r.payload_bits,
                         r.payload_bits - base.payload_bits,
                         (r.payload_bits / base.payload_bits - 1) * 100,
                         dinfo["method"],
                         dinfo["main_table_entries"] if dinfo["main_table_entries"] else "none(tree)",
                         dinfo["aux_table_entries"] if dinfo["aux_table_entries"] else (
                             "none(table)" if dinfo["method"] == "table" else "none(tree)"),
                         td])
    write_tsv("e10_limited.tsv", ["file", "max_len_limit", "actual_max_len", "payload_bits",
                                  "extra_bits", "extra_bits_percent", "decode_method",
                                  "main_table_entries", "aux_table_entries", "decode_s"], rows)


# ------------------------------------------------------------------ E11
def e11_pair(repeat):
    print("[E11] 双字节 Huffman（拓展 2）")
    rows = []
    for f in BIG:
        data = read(os.path.join(DATA, f))
        for label, kw in [("byte", dict(width=1)), ("pair", dict(width=2)), ("pair,L16", dict(width=2, max_len=16))]:
            rep = repeat if f.startswith("medium") else 1
            te, r = timeit(lambda: encoder.encode(data, **kw), rep)
            td, out = timeit(lambda: decoder.decode(r.blob), rep)
            assert out[0] == data
            nsym = sum(r.freq)
            h_sym = entropy_bits_per_symbol(r.freq)
            rows.append([f, label, r.distinct_symbols, h_sym / kw["width"], r.payload_bits / len(data),
                         max(r.lengths), r.header_size, r.payload_bytes, len(r.blob),
                         len(r.blob) / len(data) * 100, out[1]["method"], te, td])
        print(f"    {f} done")
    write_tsv("e11_pair.tsv", ["file", "mode", "distinct_symbols", "entropy_bits_per_byte",
                               "payload_bits_per_byte", "max_len", "header_bytes", "payload_bytes",
                               "compressed_bytes", "ratio_percent", "decode_method",
                               "encode_s", "decode_s"], rows)


def machine_info():
    try:
        import psutil
        mem = f"{psutil.virtual_memory().total / 2 ** 30:.1f} GiB"
    except ImportError:
        mem = "unknown"
    rows = [["os", platform.platform()], ["cpu", platform.processor() or platform.machine()],
            ["cpu_count", os.cpu_count()], ["memory", mem], ["python", sys.version.split()[0]]]
    write_tsv("machine.tsv", ["key", "value"], rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", nargs="*", help="只运行指定实验，如 --only e2 e8")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repeat = 1 if a.quick else 3
    sizes = [1, 5, 10] if a.quick else [1, 5, 10, 20]
    jobs = {
        "e1": e1_correctness, "e2": e2_compression, "e4": lambda: e4_timing(repeat),
        "e5": lambda: e5_scaling(repeat, sizes), "e6": lambda: e6_variants(repeat),
        "e7": e7_header, "e8": lambda: e8_baselines(repeat), "e9": e9_memory,
        "e10": lambda: e10_limited(repeat), "e11": lambda: e11_pair(repeat),
    }
    t0 = time.perf_counter()
    machine_info()
    for k, fn in jobs.items():
        if a.only and k not in a.only:
            continue
        fn()
    print(f"全部完成，用时 {time.perf_counter() - t0:.1f} 秒")


if __name__ == "__main__":
    main()
