"""销售CSV汇总：按品类求和、Top5、导出 summary.csv"""

import csv
import os


def run_sales(input_path: str, output_path: str):
    if not os.path.exists(input_path):
        print(f"[错误] 文件不存在：{input_path}")
        return

    # 读取CSV，按品类汇总
    category_total = {}
    with open(input_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            category = row.get("category", "").strip()
            try:
                amount = float(row.get("amount", "0"))
            except (ValueError, KeyError):
                continue
            if category:
                category_total[category] = category_total.get(category, 0) + amount

    if not category_total:
        print("[提示] 没有读到有效数据，请检查CSV格式（须含 category, amount 列）。")
        return

    # 按金额降序排列
    sorted_items = sorted(category_total.items(), key=lambda x: x[1], reverse=True)
    total_all = sum(category_total.values())

    # 终端打印
    print("=" * 50)
    print("  销售汇总")
    print("=" * 50)
    print(f"{'品类':<12} {'销售额':>10}")
    print("-" * 22)
    for cat, amt in sorted_items:
        print(f"{cat:<12} \uffe5{amt:>9,.2f}")
    print("-" * 22)
    print(f"{'合计':<12} \uffe5{total_all:>9,.2f}")
    print()

    # Top5
    top5 = sorted_items[:5]
    print("  Top 5 品类：")
    for i, (cat, amt) in enumerate(top5, 1):
        pct = amt / total_all * 100 if total_all > 0 else 0
        print(f"    {i}. {cat} — \uffe5{amt:,.2f}（{pct:.1f}%）")
    print()

    # 导出 summary.csv
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["category", "total_amount", "rank"])
        for i, (cat, amt) in enumerate(sorted_items, 1):
            writer.writerow([cat, round(amt, 2), i])
    print(f"[导出] 汇总结果已保存至：{output_path}")
