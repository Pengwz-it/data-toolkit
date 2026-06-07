"""销售CSV汇总：按品类求和、Top5、导出 summary.csv"""

import csv
import io
import os
from typing import Any


def _open_csv(source: str | Any) -> tuple[csv.DictReader, list[str]]:
    """统一打开 CSV：支持文件路径、BytesIO、StringIO。
    返回 (DictReader, 错误列表)，调用方负责关闭文件对象。
    """
    errors: list[str] = []
    if isinstance(source, str):
        if not os.path.exists(source):
            return None, [f"文件不存在：{source}"]
        try:
            f = open(source, "r", encoding="utf-8-sig")
            return csv.DictReader(f), []
        except UnicodeDecodeError:
            try:
                f = open(source, "r", encoding="gbk")
                return csv.DictReader(f), []
            except Exception as e:
                return None, [f"文件编码错误：{e}"]
        except Exception as e:
            return None, [f"文件读取失败：{e}"]
    else:
        # 支持 bytes / UploadedFile / StringIO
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
            return None, [f"文件读取失败：{e}"]
        return csv.DictReader(io.StringIO(text)), []


def process_sales(source: str | Any) -> dict:
    """处理销售数据，返回结构化结果字典。
    {
        "ok": bool,
        "category_total": {cat: amount},
        "sorted_items": [(cat, amount), ...],
        "total": float,
        "errors": [str, ...],
        "warnings": [str, ...],
        "row_count": int,
        "skipped_rows": int,
    }
    """
    result = {
        "ok": False,
        "category_total": {},
        "sorted_items": [],
        "total": 0.0,
        "errors": [],
        "warnings": [],
        "row_count": 0,
        "skipped_rows": 0,
    }

    fh = None
    try:
        reader, errs = _open_csv(source)
        if not reader:
            result["errors"] = errs
            return result

        # 如果是文件路径打开，记录 fh 以便关闭
        if isinstance(source, str):
            fh = reader

        # 验证列名
        fieldnames = [fn.lower() for fn in (reader.fieldnames or [])]
        if "category" not in fieldnames:
            result["errors"].append("缺少必需的列：category（品类）")
        if "amount" not in fieldnames:
            result["errors"].append("缺少必需的列：amount（金额）")
        if result["errors"]:
            return result

        category_total: dict[str, float] = {}
        for row in reader:
            result["row_count"] += 1
            category = (row.get("category") or "").strip()
            if not category:
                result["skipped_rows"] += 1
                continue
            try:
                amount = float(row.get("amount", "0"))
            except (ValueError, KeyError):
                result["skipped_rows"] += 1
                continue
            category_total[category] = category_total.get(category, 0) + amount

        if not category_total:
            result["warnings"].append("未读取到有效数据，请检查CSV内容。")
            return result

        sorted_items = sorted(category_total.items(), key=lambda x: x[1], reverse=True)
        result["ok"] = True
        result["category_total"] = category_total
        result["sorted_items"] = sorted_items
        result["total"] = sum(category_total.values())
        if result["skipped_rows"] > 0:
            result["warnings"].append(f"跳过了 {result['skipped_rows']} 行无效数据。")

    except Exception as e:
        result["errors"].append(f"处理异常：{e}")
    finally:
        if fh and hasattr(fh, "close"):
            fh.close()

    return result


def export_summary(sorted_items: list, output_path: str) -> None:
    """导出汇总为 CSV"""
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["category", "total_amount", "rank"])
        for i, (cat, amt) in enumerate(sorted_items, 1):
            writer.writerow([cat, round(amt, 2), i])


def run_sales(input_path: str, output_path: str):
    """CLI 入口：处理并以终端格式打印结果"""
    result = process_sales(input_path)

    if result["errors"]:
        for e in result["errors"]:
            print(f"[错误] {e}")
        return
    if result["warnings"]:
        for w in result["warnings"]:
            print(f"[提示] {w}")
        if not result["ok"]:
            return

    sorted_items = result["sorted_items"]
    total_all = result["total"]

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

    top5 = sorted_items[:5]
    print("  Top 5 品类：")
    for i, (cat, amt) in enumerate(top5, 1):
        pct = amt / total_all * 100 if total_all > 0 else 0
        print(f"    {i}. {cat} — \uffe5{amt:,.2f}（{pct:.1f}%）")
    print()

    export_summary(sorted_items, output_path)
    print(f"[导出] 汇总结果已保存至：{output_path}")
