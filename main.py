"""Huffman 编码与压缩工具 —— 命令行入口【模块 E】

用法（在 huffman-tool 目录下运行）：
    python main.py encode <输入文件> --out X.bin [--stats S.tsv] [--codes C.tsv]
                          [--mode byte|pair] [--max-len L] [--tree minheap|heapq|twoqueue]
                          [--encoder join|bitwise] [--raw-fallback]
    python main.py decode <X.bin> --out <还原文件> [--decoder multi|table|tree]
    python main.py verify <文件a> <文件b>        # 逐字节比较，一致退出码 0，否则 1
    python main.py info   <X.bin> [--show N]      # 查看压缩文件的文件头与码表
"""

import argparse
import os
import sys
import time

from huffman import decoder, encoder, fileformat
from huffman.canonical import canonical_codes, code_string, is_prefix_free, kraft_sum
from huffman.report import entropy_bits_per_symbol, write_codes, write_stats


def _read(path: str) -> bytes:
    with open(path, "rb") as f:          # 必须二进制模式读取
        return f.read()


def _write(path: str, data: bytes) -> None:
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def cmd_encode(a) -> int:
    t0 = time.perf_counter()
    data = _read(a.input)
    t_read = time.perf_counter() - t0
    width = 2 if a.mode == "pair" else 1
    res = encoder.encode(data, width=width, builder=a.tree, max_len=a.max_len,
                         method=a.encoder, raw_fallback=a.raw_fallback)
    t1 = time.perf_counter()
    _write(a.out, res.blob)
    t_write = time.perf_counter() - t1
    total = t_read + sum(res.timings.values()) + t_write

    ok = None
    t_verify = 0.0
    if not a.no_verify:                   # 立即在内存中解码一次，确认无损
        t2 = time.perf_counter()
        restored, _ = decoder.decode(res.blob)
        ok = restored == data
        t_verify = time.perf_counter() - t2

    if a.stats:
        write_stats(a.stats, a.input, res, ok, len(data))
    if a.codes:
        write_codes(a.codes, res)

    n = len(data)
    h = entropy_bits_per_symbol(res.freq)
    nsym = sum(res.freq)
    avg = res.payload_bits / nsym if nsym else 0.0
    print(f"输入文件        : {a.input}")
    print(f"原始大小        : {n} 字节")
    print(f"符号模式        : {'双字节' if width == 2 else '单字节'}"
          + (f"，限长 L={a.max_len}" if a.max_len else ""))
    print(f"不同符号数      : {res.distinct_symbols}")
    print(f"熵 H            : {h:.4f} 位/符号   平均码长 L: {avg:.4f} 位/符号   最长码长: {max(res.lengths) if nsym else 0}")
    print(f"理论最小位数    : {h * nsym:.0f} 位 (H·N)")
    print(f"payload         : {res.payload_bits} 位 = {res.payload_bytes} 字节")
    print(f"文件头          : {res.header_size} 字节" + ("（已回退为原样存储）" if res.mode == fileformat.MODE_RAW else ""))
    print(f"压缩文件        : {len(res.blob)} 字节   压缩率: {len(res.blob) / n * 100 if n else 0:.2f}%")
    print("耗时(秒)        : 读 {:.3f} | 统计 {:.3f} | 建树 {:.4f} | 码表 {:.4f} | 编码 {:.3f} | 打包 {:.3f} | 写 {:.3f} | 合计 {:.3f}".format(
        t_read, res.timings["count"], res.timings["build"], res.timings["canonical"],
        res.timings["encode"], res.timings["pack"], t_write, total))
    if a.no_verify:
        print("往返校验        : 未校验 (已指定 --no-verify)")
    else:
        print(f"往返校验        : {'通过' if ok else '失败'} (解码校验耗时 {t_verify:.3f} 秒)")
    print(f"已写出          : {a.out}" + (f", {a.stats}" if a.stats else "") + (f", {a.codes}" if a.codes else ""))
    return 0 if (ok is not False) else 1


def cmd_decode(a) -> int:
    t0 = time.perf_counter()
    blob = _read(a.input)
    data, info = decoder.decode(blob, method=a.decoder)
    _write(a.out, data)
    print(f"解码方法 : {info['method']}")
    print(f"还原大小 : {len(data)} 字节 (CRC32 校验通过)")
    print(f"耗时     : {time.perf_counter() - t0:.3f} 秒（含读写），解码 {info['time']:.3f} 秒")
    print(f"已写出   : {a.out}")
    return 0


def cmd_verify(a) -> int:
    x, y = _read(a.a), _read(a.b)
    if x == y:
        print(f"一致：两个文件逐字节相同（{len(x)} 字节）")
        return 0
    n = min(len(x), len(y))
    diff = next((i for i in range(n) if x[i] != y[i]), n)
    print(f"不一致：大小 {len(x)} vs {len(y)}，第一个不同的字节位于偏移 {diff}")
    return 1


def cmd_info(a) -> int:
    blob = _read(a.input)
    h, payload = fileformat.unpack(blob)
    print(f"文件            : {a.input} ({len(blob)} 字节)")
    print(f"模式            : {'Huffman' if h.mode == fileformat.MODE_HUFFMAN else '原样存储'}，符号宽度 {h.sym_width} 字节")
    print(f"原始大小        : {h.original_size} 字节，CRC32 = {h.crc32:08x}")
    print(f"码表项数        : {len(h.table)}，尾部字节 {len(h.tail)}，填充位 {h.pad_bits}")
    print(f"文件头 / payload: {h.size()} / {len(payload)} 字节")
    if h.table:
        lens = [l for _, l in h.table]
        codes = canonical_codes(lens)
        print(f"前缀性          : {'满足' if is_prefix_free(codes, lens) else '不满足'}；Kraft 和 = {kraft_sum(lens)}")
        print(f"码长范围        : {min(lens)} ~ {max(lens)}")
        rows = sorted(zip(h.table, codes), key=lambda r: (r[0][1], r[0][0]))
        print(f"\n码表（按码长排序，显示前 {a.show} 项）：")
        print("symbol\tchar\tlen\tcode")
        for (s, l), c in rows[:a.show]:
            raw = s.to_bytes(h.sym_width, "big")
            ch = "".join(chr(b) if 32 <= b < 127 else "." for b in raw)
            sym = str(s) if h.sym_width == 1 else f"{s:04x}"
            print(f"{sym}\t{ch!r}\t{l}\t{code_string(c, l)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Huffman 编码与压缩工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("encode", help="压缩文件")
    e.add_argument("input")
    e.add_argument("--out", required=True, help="输出压缩文件路径")
    e.add_argument("--stats", help="输出 stats.tsv 路径")
    e.add_argument("--codes", help="输出 codes.tsv 路径")
    e.add_argument("--mode", choices=["byte", "pair"], default="byte",
                   help="byte=单字节符号(默认)；pair=双字节符号(拓展)")
    e.add_argument("--max-len", type=int, default=0,
                   help="限长 Huffman 的最大码长(拓展，Package-Merge)；0 表示不限长")
    e.add_argument("--tree", choices=["minheap", "heapq", "twoqueue"], default="minheap",
                   help="建树方法")
    e.add_argument("--encoder", choices=["join", "bitwise"], default="join", help="位流生成方法")
    e.add_argument("--raw-fallback", action="store_true", help="压缩无收益时原样存储")
    e.add_argument("--no-verify", action="store_true", help="跳过内存中的往返校验")
    e.set_defaults(func=cmd_encode)

    d = sub.add_parser("decode", help="解压文件")
    d.add_argument("input")
    d.add_argument("--out", required=True)
    d.add_argument("--decoder", choices=["multi", "table", "tree"], default="multi")
    d.set_defaults(func=cmd_decode)

    v = sub.add_parser("verify", help="逐字节比较两个文件（Windows 下替代 cmp）")
    v.add_argument("a")
    v.add_argument("b")
    v.set_defaults(func=cmd_verify)

    i = sub.add_parser("info", help="查看压缩文件头与码表")
    i.add_argument("input")
    i.add_argument("--show", type=int, default=20)
    i.set_defaults(func=cmd_info)
    return p


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
