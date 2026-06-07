"""数据处理工具箱 - 主入口

支持三个子命令：
  sales    销售CSV汇总：按品类求和、Top5、导出summary.csv
  clean    日志清洗：过滤空行、统一日期格式、统计错误码
  expense  个人记账：按类别汇总当月支出
"""

import argparse
import sys

from src.sales import run_sales
from src.cleaner import run_cleaner
from src.tracker import run_tracker


def main():
    parser = argparse.ArgumentParser(
        description="数据处理工具箱 — 销售汇总 / 日志清洗 / 个人记账",
        prog="python main.py",
    )
    subparsers = parser.add_subparsers(dest="command", help="可用子命令")

    # ---------- sales ----------
    sp_sales = subparsers.add_parser("sales", help="销售CSV汇总：按品类求和、Top5、导出")
    sp_sales.add_argument("--input", required=True, metavar="CSV路径", help="销售数据CSV文件")
    sp_sales.add_argument("--output", default="summary.csv", metavar="输出路径", help="导出汇总CSV（默认 summary.csv）")

    # ---------- clean ----------
    sp_clean = subparsers.add_parser("clean", help="日志清洗：过滤空行、统一日期、统计错误码")
    sp_clean.add_argument("--input", required=True, metavar="CSV路径", help="日志数据CSV文件")

    # ---------- expense ----------
    sp_expense = subparsers.add_parser("expense", help="个人记账：按类别汇总当月支出")
    sp_expense.add_argument("--input", required=True, metavar="CSV路径", help="记账数据CSV文件")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    # 分发到对应模块
    if args.command == "sales":
        run_sales(args.input, args.output)
    elif args.command == "clean":
        run_cleaner(args.input)
    elif args.command == "expense":
        run_tracker(args.input)


if __name__ == "__main__":
    main()
