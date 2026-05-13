"""临时诊断脚本：检查三张表里有哪些站点名没有映射。"""
import pandas as pd
from pathlib import Path
from config import BY_CN, BY_ALIAS, BY_IATA

# ── 自动扫描 input/ 目录，不依赖固定文件名 ────────────────────────────
input_dir = Path("input")

xls_files  = sorted(input_dir.glob("*.xls"))
xlsx_files = sorted(input_dir.glob("*.xlsx"))

print("=== input 目录下找到的文件 ===")
for f in xls_files + xlsx_files:
    print(f"  [{f.suffix}] {f.name}")

def find_file(keyword):
    for f in xls_files + xlsx_files:
        if keyword in f.name:
            return f
    raise FileNotFoundError(
        f"找不到包含「{keyword}」的文件！\n"
        f"input/ 目录下的文件：{[f.name for f in xls_files + xlsx_files]}"
    )

flight_file = find_file("航班动态")
fuel_file   = find_file("实际油量")
qar_file    = find_file("QAR")

print(f"\n✅ 匹配结果：")
print(f"  航班动态 → {flight_file.name}")
print(f"  实际油量 → {fuel_file.name}")
print(f"  QAR数据  → {qar_file.name}")

# ── 读取 ────────────────────────────────────────────────────────────
engine_map = {".xls": "xlrd", ".xlsx": "openpyxl"}

df_flight = pd.read_excel(flight_file, dtype=str, engine=engine_map[flight_file.suffix])
df_fuel   = pd.read_excel(fuel_file,   dtype=str, engine=engine_map[fuel_file.suffix])
df_qar    = pd.read_excel(qar_file,    dtype=str, engine=engine_map[qar_file.suffix])

# ── 诊断未映射站点（中文名+别名都算已映射）────────────────────────────
def get_unmapped_cn(values: list) -> list:
    """返回未在 airports.json 中文名或别名里找到的站点名"""
    seen = set()
    result = []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.add(v)
            if v not in BY_CN and v not in BY_ALIAS:
                result.append(v)
    return result

def get_unmapped_iata(values: list) -> list:
    """返回未在 airports.json IATA 码里找到的三字码"""
    seen = set()
    result = []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.add(v)
            if v not in BY_IATA:
                result.append(v)
    return result

print("\n=== 航班动态 - 始发站 未映射 ===")
if "始发站" in df_flight.columns:
    result = get_unmapped_cn(df_flight["始发站"].dropna().tolist())
    print(result if result else "✅ 全部已映射")
else:
    print(f"❌ 找不到「始发站」列，实际列名：{list(df_flight.columns[:10])}")

print("\n=== 航班动态 - 到达站 未映射 ===")
if "到达站" in df_flight.columns:
    result = get_unmapped_cn(df_flight["到达站"].dropna().tolist())
    print(result if result else "✅ 全部已映射")
else:
    print(f"❌ 找不到「到达站」列，实际列名：{list(df_flight.columns[:10])}")

print("\n=== 实际油量 - 起飞站 未映射 ===")
if "起飞站" in df_fuel.columns:
    result = get_unmapped_cn(df_fuel["起飞站"].dropna().tolist())
    print(result if result else "✅ 全部已映射")
else:
    print(f"❌ 找不到「起飞站」列，实际列名：{list(df_fuel.columns[:10])}")

print("\n=== 实际油量 - 落地站 未映射 ===")
if "落地站" in df_fuel.columns:
    result = get_unmapped_cn(df_fuel["落地站"].dropna().tolist())
    print(result if result else "✅ 全部已映射")
else:
    print(f"❌ 找不到「落地站」列，实际列名：{list(df_fuel.columns[:10])}")

print("\n=== QAR数据 - FOC起飞机场三码 未映射 ===")
if "FOC起飞机场三码" in df_qar.columns:
    result = get_unmapped_iata(df_qar["FOC起飞机场三码"].dropna().tolist())
    print(result if result else "✅ 全部已映射")
else:
    print(f"❌ 找不到「FOC起飞机场三码」列，实际列名：{list(df_qar.columns[:10])}")