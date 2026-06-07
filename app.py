"""数据处理工具箱 - Web 界面
启动方式：streamlit run app.py
"""

import io
import os

import plotly.express as px
import streamlit as st

from src.sales import export_summary, process_sales
from src.cleaner import process_cleaner
from src.tracker import process_tracker

# ---- 页面设置 ----
st.set_page_config(
    page_title="数据处理工具箱",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- 侧边栏导航 ----
st.sidebar.title("🛠️ 数据处理工具箱")
page = st.sidebar.radio(
    "选择功能",
    ["📊 销售汇总", "🧹 日志清洗", "💰 个人记账"],
    label_visibility="collapsed",
)
st.sidebar.markdown("---")
st.sidebar.caption("支持上传 CSV 文件，处理后可下载结果。")

# ---- 侧边栏：全局默认图形类型 ----
st.sidebar.subheader("⚙️ 显示设置")

CHART_TYPE_LABELS = ["📊 柱状图", "🥧 饼图", "📈 折线图", "📐 面积图"]
CHART_TYPE_VALUES = ["bar", "pie", "line", "area"]

if "default_chart_type" not in st.session_state:
    st.session_state["default_chart_type"] = 0

# 记录切换前值，用于判断是否需要重置各页面
_prev_default = st.session_state["default_chart_type"]

st.sidebar.selectbox(
    "默认图形类型",
    range(len(CHART_TYPE_LABELS)),
    format_func=lambda i: CHART_TYPE_LABELS[i],
    key="default_chart_type",
    help="所有页面打开时默认展示的图形类型，各页面可单独切换。",
)

# 全局默认变更时，同步重置各页面的独立选择
if st.session_state["default_chart_type"] != _prev_default:
    for pfx in ["sales", "cleaner", "expense"]:
        st.session_state[f"{pfx}_chart_type"] = st.session_state["default_chart_type"]

# ==================== 通用：文件上传组件 ====================


def file_uploader_component(label: str, help_text: str = ""):
    """统一的文件上传组件，带示例数据按钮（session_state 持久化）"""
    # 确定属于哪个功能页面
    if "销售" in label:
        sample_name = "sample_sales"
    elif "日志" in label:
        sample_name = "sample_logs"
    else:
        sample_name = "sample_expenses"

    sample_state_key = f"loaded_{sample_name}"  # 持久化标记
    uploaded = None

    # 优先：用户主动上传的文件
    uploaded = st.file_uploader(label, type=["csv"], help=help_text)

    if uploaded is None:
        # 无上传文件时，显示"使用示例数据"按钮
        c_left, c_right = st.columns([1, 4])
        with c_left:
            if st.button("📦 使用示例数据", use_container_width=True):
                st.session_state[sample_state_key] = True
        with c_right:
            if not st.session_state.get(sample_state_key):
                st.caption(help_text or "请上传一个 CSV 文件，或点击左侧按钮使用示例数据。")

        # 展示样例数据前 5 行，供用户参考格式
        if not st.session_state.get(sample_state_key):
            base = os.path.join(os.path.dirname(__file__), "data")
            sample_path = os.path.join(base, f"{sample_name}.csv")
            if os.path.exists(sample_path):
                with st.expander("📋 查看样例数据格式（前 5 行）", expanded=False):
                    import pandas as pd
                    try:
                        preview = pd.read_csv(sample_path).head(5)
                        st.dataframe(preview, use_container_width=True, hide_index=True)
                        # 显示列名说明
                        cols_desc = "、".join(preview.columns.tolist())
                        st.caption(f"CSV 必要列：{cols_desc}")
                    except Exception:
                        pass  # 读取失败则静默跳过

    # 如果曾点击过"使用示例数据"，从磁盘读取（跨 rerun 有效）
    if uploaded is None and st.session_state.get(sample_state_key):
        base = os.path.join(os.path.dirname(__file__), "data")
        sample_path = os.path.join(base, f"{sample_name}.csv")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                uploaded = f.read()

    # 用户重新上传真实文件时，清除示例标记
    if uploaded is not None and hasattr(uploaded, "name"):
        st.session_state[sample_state_key] = False

    return uploaded


def show_messages(result: dict):
    """统一展示错误与警告"""
    if result.get("errors"):
        for e in result["errors"]:
            st.error(f"❌ {e}")
    if result.get("warnings"):
        for w in result["warnings"]:
            st.warning(f"⚠️ {w}")


def chart_type_selector(key_prefix: str) -> str:
    """渲染图表类型选择器，返回选中的 chart_type（初始值跟随全局默认）"""
    state_key = f"{key_prefix}_chart_type"

    if state_key not in st.session_state:
        st.session_state[state_key] = st.session_state.get("default_chart_type", 0)

    idx = st.selectbox(
        "图形类型",
        range(len(CHART_TYPE_LABELS)),
        format_func=lambda i: CHART_TYPE_LABELS[i],
        index=st.session_state[state_key],
        key=state_key,
    )
    return CHART_TYPE_VALUES[idx]


def render_chart(
    labels: list,
    values: list,
    chart_type: str,
    title: str = "",
):
    """根据选择的图表类型渲染 Plotly 图表"""
    df_chart = {"标签": labels, "数值": values}

    if chart_type == "bar":
        fig = px.bar(df_chart, x="标签", y="数值", title=title, text_auto=".1f")
        fig.update_layout(xaxis_title="", yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)

    elif chart_type == "pie":
        fig = px.pie(
            df_chart,
            names="标签",
            values="数值",
            title=title,
            hole=0.3,  # 环形饼图更现代
        )
        fig.update_traces(textinfo="percent+label")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    elif chart_type == "line":
        fig = px.line(df_chart, x="标签", y="数值", title=title, markers=True)
        fig.update_layout(xaxis_title="", yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)

    elif chart_type == "area":
        fig = px.area(df_chart, x="标签", y="数值", title=title)
        fig.update_layout(xaxis_title="", yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)


# ==================== 页面1：销售汇总 ====================
if page == "📊 销售汇总":
    st.title("📊 销售数据汇总")
    st.markdown("上传销售 CSV，按**品类**汇总金额，查看 Top 5 排名，并导出结果。")

    uploaded = file_uploader_component(
        "上传销售 CSV 文件",
        "CSV 需包含 category（品类）和 amount（金额）列。",
    )

    if uploaded is not None:
        result = process_sales(uploaded)
        show_messages(result)

        if result["ok"] and result["sorted_items"]:
            import pandas as pd

            # 汇总表格
            df = pd.DataFrame(result["sorted_items"], columns=["品类", "销售额"])
            df["占比"] = (df["销售额"] / result["total"] * 100).round(1).astype(str) + "%"
            df["排名"] = range(1, len(df) + 1)

            col1, col2 = st.columns([1, 1])

            with col1:
                st.subheader("品类汇总表")
                st.dataframe(df.set_index("排名"), use_container_width=True)
                st.metric("总销售额", f"¥{result['total']:,.2f}")

            with col2:
                chart_type = chart_type_selector("sales")
                top5 = df.head(5)
                render_chart(
                    labels=top5["品类"].tolist(),
                    values=top5["销售额"].tolist(),
                    chart_type=chart_type,
                    title="Top 5 品类",
                )

            # 下载按钮
            st.markdown("---")
            c1, c2 = st.columns([1, 3])
            with c1:
                # 生成 CSV 供下载
                buf = io.StringIO()
                import csv

                w = csv.writer(buf)
                w.writerow(["category", "total_amount", "rank"])
                for i, item in enumerate(result["sorted_items"], 1):
                    w.writerow([item[0], round(item[1], 2), i])
                st.download_button(
                    label="⬇️ 下载 summary.csv",
                    data=buf.getvalue().encode("utf-8-sig"),
                    file_name="summary.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

# ==================== 页面2：日志清洗 ====================
elif page == "🧹 日志清洗":
    st.title("🧹 日志清洗与统计")
    st.markdown("上传日志 CSV，自动过滤空行、统一日期格式、统计错误码。")

    uploaded = file_uploader_component(
        "上传日志 CSV 文件",
        "CSV 需包含 timestamp（日期）、level（级别）、error_code（错误码）列。",
    )

    if uploaded is not None:
        result = process_cleaner(uploaded)
        show_messages(result)

        if result["ok"]:
            # 统计指标
            col1, col2, col3 = st.columns(3)
            col1.metric("有效记录", result["total_raw"])
            col2.metric("过滤空行", result["skipped_empty"])
            col3.metric("错误码种类数", len(result["error_counter"]))

            import pandas as pd

            col_left, col_right = st.columns([1, 1])

            with col_left:
                st.subheader("错误码统计")
                ec = result["error_counter"]
                if ec:
                    df_ec = pd.DataFrame(
                        {"错误码": list(ec.keys()), "次数": list(ec.values())}
                    ).sort_values("次数", ascending=False)
                    st.dataframe(df_ec.set_index("错误码"), use_container_width=True)
                    chart_type = chart_type_selector("cleaner")
                    render_chart(
                        labels=df_ec["错误码"].tolist(),
                        values=df_ec["次数"].tolist(),
                        chart_type=chart_type,
                        title="错误码分布",
                    )
                else:
                    st.info("未检测到错误码。")

            with col_right:
                st.subheader("清洗后数据预览")
                if result["records"]:
                    df_records = pd.DataFrame(result["records"][:20])
                    st.dataframe(df_records, use_container_width=True)
                    if result["total_raw"] > 20:
                        st.caption(f"… 共 {result['total_raw']} 条，仅显示前 20 条")

            # 下载清洗后的数据
            if result["records"]:
                st.markdown("---")
                import csv

                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=result["records"][0].keys())
                w.writeheader()
                w.writerows(result["records"])
                st.download_button(
                    label="⬇️ 下载清洗后的 CSV",
                    data=buf.getvalue().encode("utf-8-sig"),
                    file_name="cleaned_logs.csv",
                    mime="text/csv",
                )

# ==================== 页面3：个人记账 ====================
elif page == "💰 个人记账":
    st.title("💰 个人记账汇总")
    st.markdown("上传记账 CSV，按**类别**汇总指定月份的支出。")

    imported_month = False
    col_upload, col_month = st.columns([2, 1])
    with col_upload:
        uploaded = file_uploader_component(
            "上传记账 CSV 文件",
            "CSV 需包含 date（日期）、category（类别）、amount（金额）列。",
        )
    with col_month:
        now_month = st.date_input("筛选月份").month if not imported_month else None
        now_year_sel = st.date_input("筛选年份", key="year_input").year if not imported_month else None
        if not imported_month and uploaded is None:
            st.caption("默认当前月份，可自行调整。")

    if uploaded is not None:
        result = process_tracker(uploaded, year=now_year_sel, month=now_month)
        show_messages(result)

        if result["ok"] and result["sorted_items"]:
            import pandas as pd

            total = result["total"]
            df = pd.DataFrame(result["sorted_items"], columns=["类别", "金额"])
            df["占比"] = (df["金额"] / total * 100).round(1).astype(str) + "%"

            col1, col2 = st.columns([1, 1])

            with col1:
                st.subheader(f"{result['month_label']} 分类汇总")
                st.dataframe(df.set_index("类别"), use_container_width=True)
                st.metric("月总支出", f"¥{total:,.2f}")

            with col2:
                chart_type = chart_type_selector("expense")
                if len(result["sorted_items"]) > 1:
                    render_chart(
                        labels=[item[0] for item in result["sorted_items"]],
                        values=[item[1] for item in result["sorted_items"]],
                        chart_type=chart_type,
                        title="支出占比",
                    )

            # 底部统计
            st.markdown("---")
            c1, c2, c3 = st.columns(3)
            c1.metric("当月记录数", result["records_in_month"])
            c2.metric("跨月记录（未计入）", result["records_out_month"])
            c3.metric("跳过无效行", result["skipped_rows"])

            # 下载
            buf = io.StringIO()
            import csv

            w = csv.writer(buf)
            w.writerow(["category", "total_amount", "month"])
            for item in result["sorted_items"]:
                w.writerow([item[0], round(item[1], 2), result["month_label"]])
            st.download_button(
                label="⬇️ 下载支出汇总 CSV",
                data=buf.getvalue().encode("utf-8-sig"),
                file_name=f"expense_{result['month_label'].replace('年','_').replace('月','')}.csv",
                mime="text/csv",
            )


# ---- 页脚 ----
st.sidebar.markdown("---")
st.sidebar.caption("CLI 入口：`python main.py sales|clean|expense --input <文件>`")
