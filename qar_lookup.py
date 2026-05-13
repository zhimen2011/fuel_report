"""QAR lookup module – attaches QAR data for ALL flights."""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

_QAR_COLS_TO_ATTACH = [
    "_match_key",
    "轮挡油量KG",
    "空中耗油(KG)",
    "预计耗油",
    "FOC耗油量(KG)",
    "起飞总油量",
    "落地总油量",
    "是否备降航班 Y N",
    "是否QAR缺失",
    "备注",
]


def find_qar_matches(
    flight_df: pd.DataFrame,
    qar_df: pd.DataFrame,
) -> pd.DataFrame:
    """Find QAR rows for all flight records.

    Args:
        flight_df (pd.DataFrame): Flight dataframe.
            必须包含列：_match_key
        qar_df (pd.DataFrame): Cleaned QAR dataframe.
            必须至少包含列：_match_key，其余列按实际存在自动选取

    Returns:
        pd.DataFrame: Matched slim QAR dataframe.
            返回列：
            - _match_key
            - _qar_轮挡油量KG / _qar_空中耗油(KG) / ...
    """
    if flight_df.empty:
        return pd.DataFrame(columns=["_match_key"])

    available_cols = ["_match_key"] + [
        c for c in _QAR_COLS_TO_ATTACH
        if c != "_match_key" and c in qar_df.columns
    ]
    qar_slim = qar_df[available_cols].copy()

    keys_needed = flight_df["_match_key"].dropna().unique()
    qar_slim = qar_slim[qar_slim["_match_key"].isin(keys_needed)]
    qar_slim = qar_slim.drop_duplicates(subset="_match_key", keep="first")

    rename_map = {
        col: f"_qar_{col}"
        for col in available_cols
        if col != "_match_key"
    }
    qar_slim = qar_slim.rename(columns=rename_map)

    logger.info(
        "QAR 查询：全部航班 %d 条，命中 %d 条，未命中 %d 条",
        len(keys_needed), len(qar_slim), len(keys_needed) - len(qar_slim),
    )
    return qar_slim.reset_index(drop=True)


def attach_qar_records_for_outliers(
    report_df: pd.DataFrame,
    qar_df: pd.DataFrame,
) -> pd.DataFrame:
    """Attach QAR data to ALL flight records.

    Args:
        report_df (pd.DataFrame): Report dataframe after calculation.
            必须包含列：_match_key
        qar_df (pd.DataFrame): Cleaned QAR dataframe.

    Returns:
        pd.DataFrame: Report dataframe with QAR fields attached.
            新增/更新列：
            - QAR轮挡油量
            - QAR空中耗油
            - QAR起飞总油量
            - QAR落地总油量
            - QAR计划耗油
            - QAR备注
            - _qar_matched
            - _备注
    """
    df = report_df.copy()

    if "_备注" not in df.columns:
        df["_备注"] = ""

    qar_output_cols = [
        "QAR轮挡油量",
        "QAR空中耗油",
        "QAR起飞总油量",
        "QAR落地总油量",
        "QAR计划耗油",
        "QAR备注",
    ]
    for col in qar_output_cols:
        if col not in df.columns:
            df[col] = pd.NA

    df["_qar_matched"] = False

    all_flights_df = df[["_match_key"]].copy()
    qar_matched = find_qar_matches(all_flights_df, qar_df)

    if qar_matched.empty or "_match_key" not in qar_matched.columns:
        logger.warning("QAR 数据中无任何匹配记录")
        df["_备注"] = df["_备注"].apply(lambda x: _append_note(x, "QAR数据缺失"))
        return df.reset_index(drop=True)

    df = df.merge(qar_matched, on="_match_key", how="left", suffixes=("", "_qardup"))

    dup_cols = [c for c in df.columns if c.endswith("_qardup")]
    if dup_cols:
        df = df.drop(columns=dup_cols)

    df["_qar_matched"] = df["_match_key"].isin(qar_matched["_match_key"].values)

    col_map = {
        "QAR轮挡油量": "_qar_轮挡油量KG",
        "QAR空中耗油": "_qar_空中耗油(KG)",
        "QAR起飞总油量": "_qar_起飞总油量",
        "QAR落地总油量": "_qar_落地总油量",
        "QAR计划耗油": "_qar_预计耗油",
    }
    for out_col, src_col in col_map.items():
        if src_col in df.columns:
            df[out_col] = df[src_col]

    def _build_qar_remark(row) -> str:
        parts = []

        raw = row.get("_qar_备注", "")
        if pd.notna(raw) and str(raw).strip():
            parts.append(str(raw).strip())

        if str(row.get("_qar_是否备降航班 Y N", "")).strip().upper() == "Y":
            parts.append("备降航班")

        if str(row.get("_qar_是否QAR缺失", "")).strip().upper() == "Y":
            parts.append("QAR原始数据缺失")

        return "；".join(parts) if parts else ""

    if "_qar_备注" in df.columns or "_qar_是否备降航班 Y N" in df.columns:
        df["QAR备注"] = df.apply(_build_qar_remark, axis=1)

    hit_mask = df["_qar_matched"]
    miss_mask = ~df["_qar_matched"]

    df.loc[hit_mask, "_备注"] = df.loc[hit_mask, "_备注"].apply(
        lambda x: _append_note(x, "已补充QAR核验数据")
    )
    df.loc[miss_mask, "_备注"] = df.loc[miss_mask, "_备注"].apply(
        lambda x: _append_note(x, "QAR数据缺失")
    )

    qar_temp_cols = [c for c in df.columns if c.startswith("_qar_")]
    df = df.drop(columns=qar_temp_cols, errors="ignore")

    logger.info(
        "QAR 补充完成（全量）：命中 %d 条，缺失 %d 条",
        int(hit_mask.sum()),
        int(miss_mask.sum()),
    )
    return df.reset_index(drop=True)


def _append_note(existing, new_note: str) -> str:
    """Append note text without duplicate insertion."""
    existing = str(existing).strip() if pd.notna(existing) else ""
    if new_note in existing:
        return existing
    return f"{existing}；{new_note}".lstrip("；")