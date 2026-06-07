"""日志清洗：过滤空行、统一日期格式、统计错误码"""

import csv
import io
import os
import re
from collections import Counter
from typing import Any


def normalize_date(raw: str) -> str:
    """将各种日期格式统一为 YYYY-MM-DD"""
    raw = raw.strip()
    patterns = [
        (r"^(\d{4})/(\d{1,2})/(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
        (r"^(\d{4})-(\d{1,2})-(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
        (r"^(\d{4})\.(\d{1,2})\.(\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"),
    ]
    for pat, fn in patterns:
        m = re.match(pat, raw)
        if m:
            return fn(m)
    return raw


def _open_csv(source: str | Any) -> tuple[csv.DictReader | None, list[str], Any]:
    """打开 CSV 源，返回 (reader, errors, file_handle)"""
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


def process_cleaner(source: str | Any) -> dict:
    """处理日志数据，返回结构化结果。
    {
        "ok": bool,
        "records": [dict, ...],         # 清洗后的记录
        "skipped_empty": int,           # 过滤空行数
        "error_counter": {"E001": 3},  # 错误码统计
        "total_raw": int,               # 原始行数（不含空行）
        "errors": [...],
        "warnings": [...],
    }
    """
    result = {
        "ok": False,
        "records": [],
        "skipped_empty": 0,
        "error_counter": {},
        "total_raw": 0,
        "errors": [],
        "warnings": [],
    }

    fh = None
    try:
        reader, errs, fh = _open_csv(source)
        if not reader:
            result["errors"] = errs
            return result

        fieldnames = [fn.lower() for fn in (reader.fieldnames or [])]
        if "timestamp" not in fieldnames:
            result["warnings"].append("建议包含 timestamp 列以便清洗日期格式。")
        if "error_code" not in fieldnames:
            result["warnings"].append("建议包含 error_code 列以便统计错误码。")

        records = []
        skipped_empty = 0
        error_counter: Counter = Counter()

        for row in reader:
            values = [(v or "").strip() for v in row.values()]
            if all(v == "" for v in values):
                skipped_empty += 1
                continue

            if "timestamp" in row:
                raw_date = (row["timestamp"] or "").strip()
                date_part = raw_date.split(" ")[0].split("T")[0]
                row["timestamp"] = normalize_date(date_part)

            records.append(row)
            code = (row.get("error_code") or "").strip()
            if code:
                error_counter[code] += 1

        result["ok"] = True
        result["records"] = records
        result["skipped_empty"] = skipped_empty
        result["error_counter"] = dict(error_counter)
        result["total_raw"] = len(records)
        if skipped_empty > 0:
            result["warnings"].append(f"过滤了 {skipped_empty} 行空数据。")

    except Exception as e:
        result["errors"].append(f"处理异常：{e}")
    finally:
        if fh:
            fh.close()

    return result


def run_cleaner(input_path: str):
    """CLI 入口"""
    result = process_cleaner(input_path)

    if result["errors"]:
        for e in result["errors"]:
            print(f"[错误] {e}")
        return

    print("=" * 50)
    print("  日志清洗结果")
    print("=" * 50)
    print(f"  总行数（去空行后）：{result['total_raw']}")
    print(f"  过滤空行数       ：{result['skipped_empty']}")
    print()

    ec = result["error_counter"]
    if ec:
        print("  错误码统计：")
        for code, cnt in sorted(ec.items(), key=lambda x: x[1], reverse=True):
            print(f"    {code}：{cnt} 次")
    else:
        print("  未检测到错误码。")
    print()

    records = result["records"]
    print("  清洗后前 5 条记录：")
    for i, rec in enumerate(records[:5], 1):
        fields = ", ".join(f"{k}={v}" for k, v in rec.items())
        print(f"    [{i}] {fields}")
    if len(records) > 5:
        print(f"    ... 共 {len(records)} 条，此处仅显示前5条")
