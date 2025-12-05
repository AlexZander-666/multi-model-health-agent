"""Streamlit Demo UI for Multi-Model Health Agent MVP."""

import json
import os
from pathlib import Path
from typing import Optional

import requests
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
API_BASE = os.environ.get("AGENT_CORE_URL", "http://localhost:8000")
SAMPLE_VCF = BASE_DIR / "demo" / "samples" / "sample_vcf_1.vcf"
SAMPLE_REPORT_1 = BASE_DIR / "demo" / "samples" / "sample_report_1.txt"
SAMPLE_REPORT_2 = BASE_DIR / "demo" / "samples" / "sample_report_2.txt"

# Page configuration
st.set_page_config(
    page_title="Multi-model Health Agent",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Header with disclaimer
st.title("🏥 多模型健康 Agent MVP")
st.warning("⚠️ **仅供内部测试，不构成医疗建议。**")

# Sidebar for configuration
with st.sidebar:
    st.header("⚙️ 配置")
    st.text_input("Agent Core URL", value=API_BASE, key="api_url", disabled=True)
    st.divider()
    st.header("📊 系统状态")
    
    # Health check
    try:
        health_resp = requests.get(f"{API_BASE}/health", timeout=5)
        if health_resp.status_code == 200:
            st.success("✅ Agent Core 在线")
            health_data = health_resp.json()
            st.json(health_data)
        else:
            st.error(f"❌ Agent Core 异常: {health_resp.status_code}")
    except requests.RequestException as e:
        st.error(f"❌ 无法连接 Agent Core: {e}")

# Main content
col1, col2 = st.columns([1, 1])

with col1:
    st.header("📤 上传数据")
    
    with st.form("upload-form", clear_on_submit=False):
        use_sample = st.checkbox("使用示例数据", value=True, help="使用内置的示例 VCF 和报告文件")
        
        st.subheader("VCF 文件 (必需)")
        vcf_file = st.file_uploader(
            "选择 VCF 文件",
            type=["vcf"],
            help="上传基因变异数据文件",
            disabled=use_sample,
        )
        
        st.subheader("体检/化验单 (可选)")
        report_files = st.file_uploader(
            "选择报告文件",
            type=["txt", "md", "pdf", "png", "jpg"],
            accept_multiple_files=True,
            help="支持多个文件上传",
            disabled=use_sample,
        )
        
        st.subheader("补充说明 (可选)")
        notes = st.text_area(
            "手动输入补充信息",
            placeholder="例如：患者主诉头痛两周，血糖偏高...",
            height=100,
        )
        
        st.subheader("用户问题")
        user_query = st.text_input(
            "输入您的问题",
            value="结合基因与报告，请给我三条重点建议。",
            help="Agent 将基于分析结果回答此问题",
        )
        
        submitted = st.form_submit_button("🚀 启动分析链路", use_container_width=True)

with col2:
    st.header("📊 分析结果")
    result_container = st.container()

# Process submission
if submitted:
    file_entries: list[tuple[str, tuple[str, bytes, str]]] = []
    data = {"notes": notes, "user_query": user_query}
    
    # Prepare VCF file
    if use_sample:
        if SAMPLE_VCF.exists():
            file_entries.append(("vcf_file", ("sample.vcf", SAMPLE_VCF.read_bytes(), "text/plain")))
        else:
            st.error(f"示例 VCF 文件不存在: {SAMPLE_VCF}")
            st.stop()
    elif vcf_file is not None:
        file_entries.append(("vcf_file", (vcf_file.name, vcf_file.getvalue(), vcf_file.type or "text/plain")))
    else:
        st.error("❌ 必须提供 VCF 文件或启用示例数据")
        st.stop()
    
    # Prepare report files
    if use_sample:
        if SAMPLE_REPORT_1.exists():
            file_entries.append(("report_files", ("report_1.txt", SAMPLE_REPORT_1.read_bytes(), "text/plain")))
        if SAMPLE_REPORT_2.exists():
            file_entries.append(("report_files", ("report_2.txt", SAMPLE_REPORT_2.read_bytes(), "text/plain")))
    elif report_files:
        for report in report_files:
            file_entries.append((
                "report_files",
                (report.name, report.getvalue(), report.type or "application/octet-stream"),
            ))
    
    # Call API
    with st.spinner("🔄 正在处理，请稍候..."):
        try:
            response = requests.post(
                f"{API_BASE}/pipeline/run",
                data=data,
                files=file_entries,
                timeout=180,
            )
            response.raise_for_status()
        except requests.Timeout:
            st.error("❌ 请求超时，请稍后重试或检查服务状态")
            st.stop()
        except requests.ConnectionError:
            st.error(f"❌ 无法连接到 Agent Core ({API_BASE})")
            st.stop()
        except requests.HTTPError as e:
            st.error(f"❌ API 错误: {e.response.status_code} - {e.response.text}")
            st.stop()
        except requests.RequestException as e:
            st.error(f"❌ 请求失败: {e}")
            st.stop()
    
    # Display results
    payload = response.json()
    job_id = payload.get("job_id", "unknown")
    
    with result_container:
        st.success(f"✅ 任务完成！Job ID: `{job_id}`")
        
        # Status overview
        st.subheader("📋 处理状态")
        status = payload.get("status", {})
        status_cols = st.columns(len(status))
        status_icons = {
            "succeeded": "✅",
            "failed": "❌",
            "skipped": "⏭️",
            "pending": "⏳",
            "running": "🔄",
        }
        for idx, (component, state) in enumerate(status.items()):
            with status_cols[idx]:
                icon = status_icons.get(state, "❓")
                st.metric(component.upper(), f"{icon} {state}")
        
        # Results tabs
        results = payload.get("results", {})
        if results:
            st.subheader("📄 详细结果")
            tabs = st.tabs([name.upper() for name in results.keys()])
            
            for tab, (name, result) in zip(tabs, results.items()):
                with tab:
                    if name == "dialogue" and isinstance(result, dict):
                        # Special display for dialogue
                        st.markdown("### 💬 AI 回复")
                        reply = result.get("reply", "")
                        st.info(reply)
                        
                        meta_cols = st.columns(4)
                        with meta_cols[0]:
                            st.metric("风险等级", result.get("risk_level", "N/A"))
                        with meta_cols[1]:
                            st.metric("模型", result.get("model_id", "N/A"))
                        with meta_cols[2]:
                            st.metric("模式", result.get("mode", "N/A"))
                        with meta_cols[3]:
                            st.metric("延迟", f"{result.get('latency_ms', 0)}ms")
                        
                        with st.expander("查看完整 JSON"):
                            st.json(result)
                    else:
                        st.json(result)
        
        # Query endpoint hint
        st.divider()
        st.caption(f"💡 可使用 `GET /pipeline/{job_id}` 查询完整状态")

# Footer
st.divider()
st.caption("Multi-Model Health Agent MVP | 仅供内部测试")
