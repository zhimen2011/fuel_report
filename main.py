"""Program entry point for the fuel report generation workflow."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

from calculator import calculate_report_fields
from data_loader import load_flight_data, load_fuel_data, load_qar_data
from data_merger import mark_unmatched_records, merge_flight_and_fuel_data
from formatter import format_workbook
from logger import log_run_statistics, setup_logger
from qar_lookup import attach_qar_records_for_outliers
from report_builder import build_report_sheets
from config import OUTPUT_FILE_NAME, INPUT_DIR, OUTPUT_DIR


def _find_file(keyword: str) -> Path:
    """在 input/ 目录下按关键字匹配文件，找不到则报错退出。"""
    candidates = sorted(INPUT_DIR.glob("*.xls")) + sorted(INPUT_DIR.glob("*.xlsx"))
    for f in candidates:
        if keyword in f.name:
            return f
    print(f"❌ 错误：input/ 目录下找不到包含「{keyword}」的文件！", file=sys.stderr)
    print(f"   当前文件列表：{[f.name for f in candidates]}", file=sys.stderr)
    sys.exit(1)


def run_pipeline(
    flight_file: Path,
    fuel_file: Path,
    qar_file: Path,
    output_file: Path,
) -> Dict[str, Any]:
    """Run the end-to-end report generation pipeline."""

    # ── Step 1：加载数据 ──────────────────────────────────────────────────
    print("[文件] Step 1/5  加载数据...")
    df_flight = load_flight_data(flight_file)
    df_fuel = load_fuel_data(fuel_file)
    df_qar = load_qar_data(qar_file)

    # ── Step 2：合并航班动态与实际油量 ───────────────────────────────────
    print("[匹配] Step 2/5  匹配航班动态与实际油量...")
    df_merged = merge_flight_and_fuel_data(df_flight, df_fuel)
    df_merged = mark_unmatched_records(df_merged)

    # ── Step 3：计算耗油差值与正常/异常标记 ─────────────────────────────
    print("[计算] Step 3/5  计算耗油字段（按机型差值规则判定）...")
    df_calc = calculate_report_fields(df_merged)

    # ── Step 4：QAR 补充核验（全量匹配）────────────────────────────────
    print("[核验] Step 4/5  QAR数据核验补充...")
    df_final = attach_qar_records_for_outliers(df_calc, df_qar)

    # ── Step 5：构建报表 + 写出文件 ──────────────────────────────────────
    print("[报表] Step 5/5  构建报表并写出文件...")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    sheets = build_report_sheets(df_final)
    format_workbook(sheets, output_file)

    # ── 统计信息 ──────────────────────────────────────────────────────────
    stats: Dict[str, Any] = {
        "total": len(df_final),
        "fuel_matched": int(df_final["_fuel_matched"].sum())
        if "_fuel_matched" in df_final.columns else 0,
        "qar_supplemented": int(df_final["_qar_matched"].sum())
        if "_qar_matched" in df_final.columns else 0,
        "abnormal": int((df_final.get("是否正常", "") == "异常").sum()),
        "unmatched": int((df_final["_fuel_matched"] == False).sum())
        if "_fuel_matched" in df_final.columns else 0,
        "output_file": str(output_file),
    }
    return stats


def main() -> None:
    """Application main function."""
    setup_logger(log_file=Path("generate_3yue.log"))

    # ── 自动定位输入文件 ──────────────────────────────────────────────────
    flight_file = _find_file("航班动态")
    fuel_file = _find_file("实际油量")
    qar_file = _find_file("QAR")
    output_file = OUTPUT_DIR / OUTPUT_FILE_NAME

    print("=" * 55)
    print("  ✈  航班月度油耗报表生成程序")
    print("=" * 55)
    print(f"  航班动态: {flight_file.name}")
    print(f"  实际油量: {fuel_file.name}")
    print(f"  QAR 数据: {qar_file.name}")
    print(f"  输出路径: {output_file}")
    print("-" * 55)

    try:
        stats = run_pipeline(
            flight_file=flight_file,
            fuel_file=fuel_file,
            qar_file=qar_file,
            output_file=output_file,
        )
    except Exception as exc:
        print(f"\n❌ 运行失败：{exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

    log_run_statistics(stats)


if __name__ == "__main__":
    main()