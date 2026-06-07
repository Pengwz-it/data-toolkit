"""个人记账：按类别汇总当月支出"""

import csv
import io
import os
from collections import defaultdict
from datetime import datetime
from typing import Any


def _open_csv(source: str | Any):
    """统一打开 CSV"""
    errors: list[str] = []
    if isinstance(source, str):
        if not os.path.exists(source):
            return None, [f"文件不存在：{source}"], None
        try:
            f = open(source, "r", encoding="utf-8-sig")
            return csv.DictReader(f), [], f
        except UnicodeDecodeError:
            try:
                f = open(source, "r", encoding="gbk")
                return csv.DictReader(f), [], f
            except Exception as e:
                return None, [f"文件编码错误：{e}"], None
        except Exception as e:
            return None, [f"文件读取失败：{e}"], None
    else:
        try:
            if isinstance(source, bytes):
                raw = source
            elif hasattr(source, "read"):
                raw = source.read()
            else:
                raw = str(source)
            if isinstance(raw, bytes):
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("gbk")
            else:
                text = str(raw)
        except Exception as e:
            return None, [f"文件读取失败：{e}"], None
        return csv.DictReader(io.StringIO(text)), [], None


def process_tracker(
    source: str | Any,
    year: int | None = None,
    month: int | None = None,
) -> dict:
    """处理记账数据，返回结构化结果。
    year/month 为空时默认取当前年月。
    {
        "ok": bool,
        "category_total": {cat: amount},
        "sorted_items": [(cat, amount), ...],
        "total": float,
        "records_in_month": int,
        "records_out_month": int,
        "month_label": "2026年6月",
        "row_count": int,
        "skipped_rows": int,
        "errors": [...],
        "warnings": [...],
    }
    """
    result = {
        "ok": False,
        "category_total": {},
        "sorted_items": [],
        "total": 0.0,
        "records_in_month": 0,
        "records_out_month": 0,
        "month_label": "",
        "row_count": 0,
        "skipped_rows": 0,
        "errors": [],
        "warnings": [],
    }

    now = datetime.now()
    current_year = year if year is not None else now.year
    current_month = month if month is not None else now.month
    result["month_label"] = f"{current_year}年{current_month}月"

    fh = None
    try:
        reader, errs, fh = _open_csv(source)
        if not reader:
            result["errors"] = errs
            return result

        fieldnames = [fn.lower() for fn in (reader.fieldnames or [])]
        if "date" not in fieldnames:
            result["errors"].append("缺少必需的列：date（日期）")
        if "category" not in fieldnames:
            result["errors"].append("缺少必需的列：category（类别）")
        if "amount" not in fieldnames:
            result["errors"].append("缺少必需的列：amount（金额）")
        if result["errors"]:
            return result

        category_total: defaultdict[str, float] = defaultdict(float)
        records_in_month = 0
        records_out_month = 0

        for row in reader:
            result["row_count"] += 1
            raw_date = (row.get("date") or "").strip()
            try:
                dt = datetime.strptime(raw_date, "%Y-%m-%d")
            except ValueError:
                result["skipped_rows"] += 1
                continue

            if dt.year == current_year and dt.month == current_month:
                category = (row.get("category") or "").strip()
                try:
                    amount = float(row.get("amount", "0"))
                except (ValueError, KeyError):
                    result["skipped_rows"] += 1
                    continue
                if category:
                    category_total[category] += amount
                    records_in_month += 1
                else:
                    result["skipped_rows"] += 1
            else:
                records_out_month += 1

        result["ok"] = True
        result["category_total"] = dict(category_total)
        sorted_items = sorted(category_total.items(), key=lambda x: x[1], reverse=True)
        result["sorted_items"] = sorted_items
        result["total"] = sum(category_total.values())
        result["records_in_month"] = records_in_month
        result["records_out_month"] = records_out_month

        if not category_total:
            result["warnings"].append(f"{result['month_label']}暂无支出记录。")
        if result["skipped_rows"] > 0:
            result["warnings"].append(f"跳过了 {result['skipped_rows']} 行无效数据。")

    except Exception as e:
        result["errors"].append(f"处理异常：{e}")
    finally:
        if fh:
            fh.close()

    return result


def _export_expenses(sorted_items: list, output_path: str, month_label: str) -> None:
    """导出记账汇总为 CSV"""
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["category", "total_amount", "month"])
        for cat, amt in sorted_items:
            writer.writerow([cat, round(amt, 2), month_label])


def run_tracker(input_path: str):
    """CLI 入口"""
    result = process_tracker(input_path)

    if result["errors"]:
        for e in result["errors"]:
            print(f"[错误] {e}")
        return
    if result["warnings"]:
        for w in result["warnings"]:
            print(f"[提示] {w}")

    sorted_items = result["sorted_items"]
    total = result["total"]
    if not sorted_items:
        return

    print("=" * 50)
    print(f"  个人记账 — {result['month_label']} 支出汇总")
    print("=" * 50)
    print(f"  {'类别':<10} {'金额':>10} {'占比':>8}")
    print("-" * 30)
    for cat, amt in sorted_items:
        pct = amt / total * 100 if total > 0 else 0
        print(f"  {cat:<10} \uffe5{amt:>9,.2f} {pct:>7.1f}%")
    print("-" * 30)
    print(f"  {'合计':<10} \uffe5{total:>9,.2f}")
    print()
    print(f"  本月记账 {result['records_in_month']} 条，上月/跨月 {result['records_out_month']} 条未计入。")
