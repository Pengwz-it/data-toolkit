"""数据处理工具箱 - 桌面客户端
直接双击运行或 python client.py，无需浏览器。
依赖：tkinter（内置）、matplotlib、pandas
"""

import csv
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ---- 设置 matplotlib 中文字体 ----
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False

from src.sales import process_sales
from src.cleaner import process_cleaner
from src.tracker import process_tracker

# ---- 图表类型 ----
CHART_TYPE_LABELS = {
    "bar": "📊 柱状图",
    "pie": "🥧 饼图",
    "line": "📈 折线图",
    "area": "📐 面积图",
}
CHART_TYPE_ORDER = ["bar", "pie", "line", "area"]

# ---- 默认配置持久化 ----
CONFIG_PATH = os.path.join(os.path.dirname(__file__), ".config.json")


def load_config() -> dict:
    """读取配置文件"""
    defaults = {"default_chart_type": "bar"}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                defaults.update(cfg)
        except Exception:
            pass
    return defaults


def save_config(key: str, value):
    """保存单个配置项"""
    cfg = load_config()
    cfg[key] = value
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---- 功能配置 ----
FUNCTIONS = {
    "📊 销售汇总": {
        "name": "sales",
        "required_cols": "需要列：category（品类）、amount（金额）",
    },
    "🧹 日志清洗": {
        "name": "cleaner",
        "required_cols": "需要列：timestamp（日期）、level（级别）、error_code（错误码）",
    },
    "💰 个人记账": {
        "name": "expense",
        "required_cols": "需要列：date（日期）、category（类别）、amount（金额）",
    },
}


# ==================== 主窗口 ====================
class DataToolkitApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("数据处理工具箱")
        self.root.geometry("1050x700")
        self.root.minsize(850, 600)

        # 样式
        style = ttk.Style()
        style.theme_use("clam")

        self.current_file: str | None = None
        self.current_result: dict | None = None
        self.current_func_key = "sales"
        self.chart_type = load_config().get("default_chart_type", "bar")

        self._build_ui()

    # ---------- 构建界面 ----------
    def _build_ui(self):
        # == 顶部控制栏 ==
        control_frame = ttk.Frame(self.root, padding=8)
        control_frame.pack(fill="x")

        ttk.Label(control_frame, text="功能：").pack(side="left", padx=(0, 4))
        self.func_var = tk.StringVar(value="📊 销售汇总")
        func_combo = ttk.Combobox(
            control_frame,
            textvariable=self.func_var,
            values=list(FUNCTIONS.keys()),
            state="readonly",
            width=14,
        )
        func_combo.pack(side="left", padx=4)
        func_combo.bind("<<ComboboxSelected>>", self._on_func_change)

        ttk.Label(control_frame, text="文件：").pack(side="left", padx=(12, 4))
        self.file_label = ttk.Label(
            control_frame,
            text="未选择",
            foreground="gray",
            relief="sunken",
            padding=(4, 2),
            width=50,
            anchor="w",
        )
        self.file_label.pack(side="left", padx=4)

        ttk.Button(control_frame, text="📁 选择文件", command=self._choose_file).pack(
            side="left", padx=4
        )
        ttk.Button(
            control_frame, text="📦 使用样例", command=self._use_sample
        ).pack(side="left", padx=4)
        ttk.Button(
            control_frame, text="▶ 开始处理", command=self._do_process
        ).pack(side="left", padx=4)

        ttk.Label(
            control_frame,
            textvariable=self._col_hint_var(),
            foreground="gray",
        ).pack(side="left", padx=12)

        # == 主区域：左右分栏 ==
        main_pw = ttk.PanedWindow(self.root, orient="horizontal")
        main_pw.pack(fill="both", expand=True, padx=8, pady=4)

        # 左侧：表格
        table_frame = ttk.LabelFrame(main_pw, text="处理结果", padding=4)
        main_pw.add(table_frame, weight=1)

        self.tree = ttk.Treeview(table_frame, show="headings")
        self.tree.pack(fill="both", expand=True)

        scroll_y = ttk.Scrollbar(self.tree, orient="vertical", command=self.tree.yview)
        scroll_y.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll_y.set)

        # 右侧：图表 + 导出
        right_frame = ttk.Frame(main_pw)
        main_pw.add(right_frame, weight=2)

        # 图表类型选择器
        chart_control = ttk.Frame(right_frame, padding=(0, 0, 0, 4))
        chart_control.pack(fill="x")
        ttk.Label(chart_control, text="图形类型：").pack(side="left", padx=(0, 4))
        self.chart_type_var = tk.StringVar(
            value=CHART_TYPE_LABELS.get(self.chart_type, "📊 柱状图")
        )
        chart_type_combo = ttk.Combobox(
            chart_control,
            textvariable=self.chart_type_var,
            values=[CHART_TYPE_LABELS[k] for k in CHART_TYPE_ORDER],
            state="readonly",
            width=12,
        )
        chart_type_combo.pack(side="left")
        chart_type_combo.bind("<<ComboboxSelected>>", self._on_chart_type_change)

        self.chart_frame_label = ttk.LabelFrame(right_frame, text="图表", padding=4)
        self.chart_frame_label.pack(fill="both", expand=True)
        self.chart_frame = ttk.Frame(self.chart_frame_label)
        self.chart_frame.pack(fill="both", expand=True)

        # 底部导出栏
        export_bar = ttk.Frame(self.root, padding=4)
        export_bar.pack(fill="x", padx=8, pady=(0, 6))

        self.export_btn = ttk.Button(
            export_bar,
            text="💾 导出为 CSV",
            command=self._export_csv,
            state="disabled",
        )
        self.export_btn.pack(side="right")

        self.status_label = ttk.Label(export_bar, text="就绪", foreground="gray")
        self.status_label.pack(side="left")

    # ---------- 列提示 ----------
    def _col_hint_var(self):
        class HintProxy:
            def __init__(self, app):
                self.app = app

            def get(self):
                return FUNCTIONS.get(self.app.func_var.get(), {}).get("required_cols", "")

            def __repr__(self):
                return self.get()

        return HintProxy(self)

    # ---------- 回调 ----------
    def _on_func_change(self, event=None):
        self.current_file = None
        self.file_label.config(text="未选择", foreground="gray")
        self._clear_results()

    def _on_chart_type_change(self, event=None):
        """切换图表类型时重新绘制，并保存为默认"""
        label = self.chart_type_var.get()
        for k, v in CHART_TYPE_LABELS.items():
            if v == label:
                self.chart_type = k
                break
        save_config("default_chart_type", self.chart_type)
        # 如果有当前处理结果，直接重绘（无需重新处理数据）
        if self.current_result:
            self._show_chart(self.current_func_key, self.current_result)

    def _choose_file(self):
        path = filedialog.askopenfilename(
            title="选择 CSV 文件",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")],
        )
        if path:
            self.current_file = path
            self.file_label.config(text=os.path.basename(path), foreground="black")

    def _use_sample(self):
        func_name = FUNCTIONS.get(self.func_var.get(), {}).get("name", "sales")
        sample_map = {
            "sales": "sample_sales.csv",
            "cleaner": "sample_logs.csv",
            "expense": "sample_expenses.csv",
        }
        sample_file = sample_map.get(func_name, "sample_sales.csv")
        sample_path = os.path.join(os.path.dirname(__file__), "data", sample_file)
        if os.path.exists(sample_path):
            self.current_file = sample_path
            self.file_label.config(text=f"[示例] {sample_file}", foreground="green")
        else:
            messagebox.showwarning("提示", f"示例文件不存在：{sample_file}")

    def _do_process(self):
        if not self.current_file:
            messagebox.showwarning("提示", "请先选择文件或点击「使用样例」")
            return

        func_name = FUNCTIONS.get(self.func_var.get(), {}).get("name", "sales")
        try:
            if func_name == "sales":
                result = process_sales(self.current_file)
            elif func_name == "cleaner":
                result = process_cleaner(self.current_file)
            else:
                result = process_tracker(self.current_file)
        except Exception as e:
            messagebox.showerror("处理失败", f"{e}")
            return

        self.current_result = result
        self.current_func_key = func_name

        if result.get("errors"):
            msg = "\n".join(result["errors"])
            messagebox.showerror("错误", msg)
            if not result.get("ok"):
                return

        if result.get("warnings"):
            msg = "\n".join(result["warnings"])
            messagebox.showwarning("提示", msg)

        if not result.get("ok"):
            self.status_label.config(text="处理失败，无可展示数据。", foreground="red")
            return

        self._show_table(func_name, result)
        self._show_chart(func_name, result)
        self.export_btn.config(state="normal")
        self.status_label.config(text="处理完成 ✓", foreground="green")

    # ---------- 表格展示 ----------
    def _show_table(self, func_name: str, result: dict):
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = ()

        if func_name == "sales" and result.get("sorted_items"):
            self.tree["columns"] = ("排名", "品类", "销售额")
            self.tree.heading("排名", text="排名")
            self.tree.heading("品类", text="品类")
            self.tree.heading("销售额", text="销售额")
            self.tree.column("排名", width=50, anchor="center")
            self.tree.column("品类", width=100, anchor="w")
            self.tree.column("销售额", width=100, anchor="e")
            for i, (cat, amt) in enumerate(result["sorted_items"], 1):
                self.tree.insert("", "end", values=(i, cat, f"¥{amt:,.2f}"))
            # 合计行
            self.tree.insert("", "end", values=("", "合计", f"¥{result['total']:,.2f}"))

        elif func_name == "cleaner" and result.get("error_counter"):
            self.tree["columns"] = ("错误码", "次数")
            self.tree.heading("错误码", text="错误码")
            self.tree.heading("次数", text="次数")
            self.tree.column("错误码", width=100, anchor="center")
            self.tree.column("次数", width=80, anchor="e")
            ec = sorted(result["error_counter"].items(), key=lambda x: x[1], reverse=True)
            for code, cnt in ec:
                self.tree.insert("", "end", values=(code, cnt))

        elif func_name == "expense" and result.get("sorted_items"):
            self.tree["columns"] = ("类别", "金额", "占比")
            self.tree.heading("类别", text="类别")
            self.tree.heading("金额", text="金额")
            self.tree.heading("占比", text="占比")
            self.tree.column("类别", width=100, anchor="w")
            self.tree.column("金额", width=100, anchor="e")
            self.tree.column("占比", width=70, anchor="e")
            total = result["total"]
            for cat, amt in result["sorted_items"]:
                pct = f"{amt / total * 100:.1f}%" if total > 0 else "0%"
                self.tree.insert("", "end", values=(cat, f"¥{amt:,.2f}", pct))

    # ---------- 图表展示 ----------
    def _show_chart(self, func_name: str, result: dict):
        # 清空旧图表
        for w in self.chart_frame.winfo_children():
            w.destroy()

        # 数据准备
        labels, values, title, y_label = [], [], "", ""
        if func_name == "sales":
            items = result.get("sorted_items", [])[:5]
            labels = [x[0] for x in items]
            values = [x[1] for x in items]
            title = "Top 5 品类"
            y_label = "金额"
        elif func_name == "cleaner":
            ec = sorted(result.get("error_counter", {}).items(), key=lambda x: x[1], reverse=True)
            labels = [x[0] for x in ec]
            values = [x[1] for x in ec]
            title = "错误码分布"
            y_label = "次数"
        elif func_name == "expense":
            items = result.get("sorted_items", [])
            labels = [x[0] for x in items]
            values = [x[1] for x in items]
            month_label = result.get("month_label", "")
            title = f"支出占比（{month_label}）" if month_label else "支出占比"
            y_label = "金额"

        if not labels:
            l = ttk.Label(self.chart_frame, text="暂无图表数据", foreground="gray")
            l.pack(expand=True)
            return

        colors = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3",
                  "#8B8CC7", "#EBCB8B", "#81C4C6", "#D4848B", "#9FB5C4"]

        fig, ax = plt.subplots(figsize=(5, 4), dpi=100)
        ax.set_title(title, fontsize=14, fontweight="bold")

        if self.chart_type == "bar":
            bars = ax.bar(labels, values, color=colors[:len(labels)], width=0.55, edgecolor="white")
            for b, v in zip(bars, values):
                ax.text(
                    b.get_x() + b.get_width() / 2,
                    b.get_height() + max(values) * 0.01,
                    f"{v:,.1f}",
                    ha="center", va="bottom", fontsize=9,
                )
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

        elif self.chart_type == "pie":
            wedges, texts, autotexts = ax.pie(
                values,
                labels=labels,
                autopct="%1.1f%%",
                colors=colors[:len(labels)],
                startangle=90,
                pctdistance=0.6,
                wedgeprops={"width": 0.4, "edgecolor": "white", "linewidth": 1},
            )
            for t in autotexts:
                t.set_fontsize(9)
            for t in texts:
                t.set_fontsize(9)
            ax.set_ylabel("")

        elif self.chart_type == "line":
            ax.plot(labels, values, color=colors[0], marker="o", linewidth=2,
                    markersize=8, markerfacecolor="white", markeredgewidth=2)
            for x, y in zip(labels, values):
                ax.annotate(
                    f"{y:,.1f}",
                    (x, y),
                    textcoords="offset points",
                    xytext=(0, 12),
                    ha="center",
                    fontsize=9,
                )
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.set_ylim(bottom=0)

        elif self.chart_type == "area":
            ax.fill_between(
                range(len(labels)), values,
                alpha=0.35, color=colors[0],
            )
            ax.plot(range(len(labels)), values, color=colors[0], linewidth=2.5)
            for i, v in enumerate(values):
                ax.text(
                    i, v + max(values) * 0.02,
                    f"{v:,.1f}", ha="center", fontsize=9,
                )
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.set_xlim(-0.4, len(labels) - 0.6)

        if self.chart_type != "pie":
            ax.set_ylabel(y_label, fontsize=10)
        ax.tick_params(axis="x", labelsize=9)
        ax.tick_params(axis="y", labelsize=9)

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    # ---------- 导出 ----------
    def _export_csv(self):
        if not self.current_result:
            return
        path = filedialog.asksaveasfilename(
            title="保存为 CSV",
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")],
        )
        if not path:
            return
        result = self.current_result
        func_name = self.current_func_key

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                if func_name == "sales" and result.get("sorted_items"):
                    w.writerow(["category", "total_amount", "rank"])
                    for i, (cat, amt) in enumerate(result["sorted_items"], 1):
                        w.writerow([cat, round(amt, 2), i])

                elif func_name == "cleaner" and result.get("error_counter"):
                    w.writerow(["error_code", "count"])
                    for code, cnt in sorted(
                        result["error_counter"].items(), key=lambda x: x[1], reverse=True
                    ):
                        w.writerow([code, cnt])

                elif func_name == "expense" and result.get("sorted_items"):
                    w.writerow(["category", "total_amount"])
                    for cat, amt in result["sorted_items"]:
                        w.writerow([cat, round(amt, 2)])

                else:
                    messagebox.showinfo("提示", "没有可导出的数据。")
                    return

            self.status_label.config(text=f"导出成功 → {os.path.basename(path)}", foreground="green")
        except Exception as e:
            messagebox.showerror("导出失败", str(e))

    # ---------- 清空 ----------
    def _clear_results(self):
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = ()
        for w in self.chart_frame.winfo_children():
            w.destroy()
        l = ttk.Label(self.chart_frame, text="选择文件并点击「开始处理」", foreground="gray")
        l.pack(expand=True)
        self.export_btn.config(state="disabled")
        self.status_label.config(text="就绪", foreground="gray")
        self.current_result = None


# ==================== 入口 ====================
if __name__ == "__main__":
    root = tk.Tk()
    app = DataToolkitApp(root)
    root.mainloop()
