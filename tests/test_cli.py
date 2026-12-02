"""【模块 E 测试】命令行接口 encode / decode / verify / info 及输出 TSV 格式核对。"""

import csv
import os
import shutil
import subprocess
import sys

from conftest import ROOT
from main import main


def test_cli_demo_roundtrip_and_tsv_columns(tmp_path):
    inp = tmp_path / "demo_input.txt"
    inp.write_bytes(b"AAAAABBC")
    comp = tmp_path / "compressed.bin"
    stats = tmp_path / "stats.tsv"
    codes = tmp_path / "codes.tsv"
    rest = tmp_path / "restored.txt"

    assert main(["encode", str(inp), "--out", str(comp), "--stats", str(stats), "--codes", str(codes)]) == 0
    assert main(["decode", str(comp), "--out", str(rest)]) == 0
    assert main(["verify", str(inp), str(rest)]) == 0
    assert main(["info", str(comp)]) == 0
    assert rest.read_bytes() == b"AAAAABBC"

    with open(stats, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert len(rows) == 1
    r = rows[0]
    assert list(r.keys()) == ["file", "input_bytes", "distinct_symbols",
                              "payload_bits", "payload_bytes", "roundtrip_ok"]
    assert (r["file"], r["input_bytes"], r["distinct_symbols"],
            r["payload_bits"], r["payload_bytes"], r["roundtrip_ok"]) == (
        "demo_input.txt", "8", "3", "11", "2", "true"
    )

    with open(codes, encoding="utf-8") as f:
        crows = list(csv.DictReader(f, delimiter="\t"))
    assert list(crows[0].keys()) == ["byte", "frequency", "code"]
    assert [c["byte"] for c in crows] == ["65", "66", "67"]
    assert [c["frequency"] for c in crows] == ["5", "2", "1"]


def test_cli_verify_detects_diff(tmp_path):
    a = tmp_path / "a.bin"; a.write_bytes(b"hello")
    b = tmp_path / "b.bin"; b.write_bytes(b"hellx")
    assert main(["verify", str(a), str(b)]) == 1


def test_cli_pair_and_limited_mode(tmp_path):
    inp = tmp_path / "sample.bin"
    inp.write_bytes((b"2026-11-30 INFO service=api status=200\n" * 80) + b"X")
    comp = tmp_path / "pair.bin"
    rest = tmp_path / "rest.bin"
    assert main(["encode", str(inp), "--mode", "pair", "--max-len", "12", "--out", str(comp)]) == 0
    assert main(["decode", str(comp), "--out", str(rest)]) == 0
    assert rest.read_bytes() == inp.read_bytes()


def test_cli_no_verify_marks_unverified(tmp_path):
    inp = tmp_path / "demo.txt"
    inp.write_bytes(b"AAAAABBC")
    comp = tmp_path / "out.bin"
    stats = tmp_path / "stats.tsv"
    assert main(["encode", str(inp), "--out", str(comp), "--stats", str(stats), "--no-verify"]) == 0
    with open(stats, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert rows[0]["roundtrip_ok"] == "unverified"


def test_run_all_ps1_fails_on_missing_entry_or_failed_python_call(tmp_path):
    if sys.platform != "win32" or shutil.which("powershell") is None:
        return
    # 场景 1：缺少 main.py 入口时，脚本必须立即报错并返回非零退出码，绝不能打印“全部...通过”
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    ps1_src = os.path.join(ROOT, "scripts", "run_all.ps1")
    ps1_dst = scripts_dir / "run_all.ps1"
    shutil.copyfile(ps1_src, ps1_dst)

    proc1 = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1_dst)],
        capture_output=True, text=True
    )
    assert proc1.returncode != 0
    assert "通过" not in proc1.stdout

    # 场景 2：main.py 存在但返回非零退出码时，首次调用即刻中止并返回该非零退出码
    (tmp_path / "main.py").write_text("import sys; print('FAIL_ONCE'); sys.exit(2)\n", encoding="utf-8")
    proc2 = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1_dst)],
        capture_output=True, text=True
    )
    assert proc2.returncode == 2
    assert proc2.stdout.count("FAIL_ONCE") == 1
    assert "通过" not in proc2.stdout
