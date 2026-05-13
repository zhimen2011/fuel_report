"""Logging setup and statistics reporting module."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict


def setup_logger(log_file: Path = Path("generate_3yue.log")) -> None:
    """Initialize root logger: console (INFO) + file (DEBUG).

    Args:
        log_file (Path): 日志文件路径，默认 generate_3yue.log
    """
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # 控制台：INFO 及以上
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(fmt, datefmt))
    root.addHandler(console_handler)

    # 文件：DEBUG 及以上（完整记录）
    file_handler = logging.FileHandler(str(log_file), encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(fmt, datefmt))
    root.addHandler(file_handler)

    logging.info("日志初始化完成，日志文件：%s", log_file)


def log_run_statistics(stats: Dict[str, Any]) -> None:
    """Print and log final run statistics summary.

    Args:
        stats (Dict[str, Any]): Runtime statistics dict from run_pipeline().
            期望键：total, fuel_matched, qar_supplemented,
                    abnormal, unmatched, output_file, threshold
    """
    total       = stats.get("total", 0)
    matched     = stats.get("fuel_matched", 0)
    qar_supp    = stats.get("qar_supplemented", 0)
    abnormal    = stats.get("abnormal", 0)
    unmatched   = stats.get("unmatched", 0)
    output_file = stats.get("output_file", "")
    threshold   = stats.get("threshold", 0.15)

    summary = f"""
{'=' * 55}
  处理完成！
{'─' * 55}
  总航班数              : {total}
  成功匹配实际油量      : {matched} 条
  QAR 补充数据          : {qar_supp} 条
  异常航班（差值>{threshold:.0%}）: {abnormal} 条
  无法匹配数据          : {unmatched} 条
{'─' * 55}
  输出文件: {output_file}
{'=' * 55}"""

    print(summary)
    logging.info("运行统计 -> 总计:%d 匹配:%d QAR补充:%d 异常:%d 未匹配:%d",
                 total, matched, qar_supp, abnormal, unmatched)