"""日志清洗：过滤空行、统一日期格式、统计错误码"""

import csv
import os
import re
from collections import Counter


def normalize_date(raw: str) -> str:
    """将各种日期格式统一为 YYYY-MM-DD"""
    raw = raw.strip()
    # 尝试常见格式：2024/1/15, 2024-01-16, 2024.01.17
    patterns = [
        (r"^(\d{4})/(\d{1,2})/(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
        (r"^(\d{4})-(\d{1,2})-(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
        (r"^(\d{4})\.(\d{1,2})\.(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
    ]
    for pat, fn in patterns:
        m = re.match(pat, raw)
        if m:
            return fn(m)
    return raw  # 无法识别则保留原文


def run_cleaner(input_path: str):
    if not os.path.exists(input_path):
        print(f"[错误] 文件不存在：{input_path}")
        return

    records = []
    skipped_empty = 0
    error_counter = Counter()

    with open(input_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # 过滤空行（整行字段全为空或只有空白）
            values = [(v or "").strip() for v in row.values()]
            if all(v == "" for v in values):
                skipped_empty += 1
                continue

            # 统一日期格式
            if "timestamp" in row:
                # 取日期部分（去掉时间）
                raw_date = row["timestamp"].strip()
                date_part = raw_date.split(" ")[0].split("T")[0]
                row["timestamp"] = normalize_date(date_part)

            records.append(row)

            # 统计错误码
            code = row.get("error_code", "").strip()
            if code:
                error_counter[code] += 1

    # 终端打印
    print("=" * 50)
    print("  日志清洗结果")
    print("=" * 50)
    print(f"  总行数（去空行后）：{len(records)}")
    print(f"  过滤空行数       ：{skipped_empty}")
    print()

    if error_counter:
        print("  错误码统计：")
        for code, cnt in error_counter.most_common():
            print(f"    {code}：{cnt} 次")
    else:
        print("  未检测到错误码。")
    print()

    # 输出前5条清洗后的记录
    print("  清洗后前 5 条记录：")
    for i, rec in enumerate(records[:5], 1):
        fields = ", ".join(f"{k}={v}" for k, v in rec.items())
        print(f"    [{i}] {fields}")
    if len(records) > 5:
        print(f"    ... 共 {len(records)} 条，此处仅显示前5条")
