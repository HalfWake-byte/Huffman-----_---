# Huffman 编码与无损压缩

《高级算法设计与分析》课程大作业 · 参考题 04

本工具按原始字节统计频数，用手写最小堆构造 Huffman 树，再将范式码表和编码位流写入同一个压缩文件。解压时从文件头重建码表，并用 CRC32 校验还原结果。程序同样支持二进制文件和文本文件。

## 运行第一个样例

需要 Python 3.10 或更高版本。核心命令只使用标准库。解压后，打开包含 `main.py` 的目录，在终端依次运行以下命令。若系统使用 `python3` 启动 Python，将命令中的 `python` 替换为 `python3`。

```sh
python main.py encode student_data/04_huffman/demo_input.txt --out output/demo.bin --stats output/demo_stats.tsv --codes output/demo_codes.tsv
python main.py decode output/demo.bin --out output/demo_restored.txt
python main.py verify student_data/04_huffman/demo_input.txt output/demo_restored.txt
```

程序自动创建 `output/`。样例原文是 8 字节的 `AAAAABBC`，对应编码为 `A → 0`、`B → 10`、`C → 11`。有效负载共 11 位，补齐后占 2 字节，加上 31 字节的文件头，压缩文件共 33 字节。最后一条命令应显示两个文件逐字节相同，退出码为 0。可在 `results/demo_stats.tsv` 和 `results/demo_codes.tsv` 核对输出，也可直接查看随附样例的文件头。

```sh
python main.py info results/demo_compressed.bin
```

## 数据与压缩效果

`student_data/04_huffman/` 包含 7 个课程样例。除上述手算样例外，偏斜字节、模拟日志、均匀随机字节各提供 1 MiB 和 5 MiB 两种规模。下表列出默认单字节模式在 5 MiB 输入上的结果。占比按「含文件头的压缩文件大小 ÷ 原文件大小」计算。

| 输入 | 压缩文件大小 | 占原大小 |
| --- | ---: | ---: |
| 偏斜字节 | 1,644,207 字节 | 31.36% |
| 模拟日志 | 3,386,090 字节 | 64.58% |
| 均匀随机字节 | 5,243,417 字节 | 100.01% |

均匀样例中每个字节的码长都是 8 位，因此压缩文件比原文件多出 537 字节的文件头。日志中有重复的相邻字节组合，将两个字节作为一个符号、限制最大码长为 16 位后，同一份日志可压到原大小的 48.84%。可用以下命令复验。

```sh
python main.py encode student_data/04_huffman/large_5MiB_logs.txt --mode pair --max-len 16 --out output/logs_pair.bin
python main.py decode output/logs_pair.bin --out output/logs_restored.txt
python main.py verify student_data/04_huffman/large_5MiB_logs.txt output/logs_restored.txt
```

## 测试与实验

在 Windows PowerShell 中运行以下脚本，可依次压缩、解压并逐字节核对全部 7 个样例和双字节拓展样例。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_all.ps1
```

在 Linux 或 macOS 上运行 `bash scripts/run_all.sh`。

若需运行自动化测试或重新生成实验结果，先安装依赖，再按需执行对应命令。

```sh
python -m pip install -r requirements.txt
python -m pytest -q
```

| 命令 | 用途 |
| --- | --- |
| `python scripts/bench.py --only e2` | 复算全部官方样例的压缩率、熵和码长分布 |
| `python scripts/bench.py` | 运行 E1–E11，将结果写入 `results/experiments/` |
| `python scripts/plot.py` | 根据已有实验表生成 7 张图，输出到 `docs/figures/` |

## 目录

| 路径 | 内容 |
| --- | --- |
| `main.py` | 命令行入口，提供 `encode`、`decode`、`verify`、`info` |
| `huffman/` | 最小堆与双队列建树、范式码、位流读写、编解码、限长及双字节编码 |
| `student_data/04_huffman/` | 7 个官方输入文件 |
| `tests/` | 编码最优位数、边界输入、随机往返及命令行测试 |
| `scripts/` | 批量验证、实验、绘图及扩展数据生成脚本 |
| `results/` | 小样例的压缩文件与还原文件、各样例的统计表及实验结果 |
