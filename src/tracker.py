"""个人记账：按类别汇总当月支出"""

import csv
import os
from collections import defaultdict
from datetime import datetime


def run_tracker(input_path: str):
    if not os.path.exists(input_path):
        print(f"[错误] 文件不存在：{input_path}")
        return

    now = datetime.now()
    current_month = now.month
    current_year = now.year

    category_total = defaultdict(float)
    records_in_month = 0
    records_out_month = 0

    with open(input_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_date = row.get("date", "").strip()
            try:
                dt = datetime.strptime(raw_date, "%Y-%m-%d")
            except ValueError:
                # 跳过日期格式不正确的行
                continue

            if dt.year == current_year and dt.month == current_month:
                category = row.get("category", "").strip()
                try:
                    amount = float(row.get("amount", "0"))
                except (ValueError, KeyError):
                    continue
                if category:
                    category_total[category] += amount
                    records_in_month += 1
            else:
                records_out_month += 1

    # 终端打印
    month_cn = f"{current_year}年{current_month}月"
    print("=" * 50)
    print(f"  个人记账 — {month_cn} 支出汇总")
    print("=" * 50)

    if not category_total:
        print(f"  本月暂无支出记录。")
        return

    sorted_items = sorted(category_total.items(), key=lambda x: x[1], reverse=True)
    total = sum(category_total.values())

    print(f"  {'类别':<10} {'金额':>10} {'占比':>8}")
    print("-" * 30)
    for cat, amt in sorted_items:
        pct = amt / total * 100 if total > 0 else 0
        print(f"  {cat:<10} \uffe5{amt:>9,.2f} {pct:>7.1f}%")
    print("-" * 30)
    print(f"  {'合计':<10} \uffe5{total:>9,.2f}")
    print()
    print(f"  本月记账 {records_in_month} 条，上月/跨月 {records_out_month} 条未计入。")
