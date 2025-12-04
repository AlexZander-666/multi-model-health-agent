import json
import os
from pathlib import Path
from typing import Dict

import requests
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
API_BASE = os.environ.get("AGENT_CORE_URL", "http://localhost:8000")
SAMPLE_VCF = BASE_DIR / "demo" / "samples" / "sample_vcf_1.vcf"
SAMPLE_REPORT = BASE_DIR / "demo" / "samples" / "sample_report_1.txt"

st.set_page_config(page_title="Multi-model Health Agent", layout="wide")
st.title("多模型健康 Agent MVP")
st.caption("仅供内部测试，不构成医疗建议。")

status_container = st.empty()

with st.form("upload-form"):
    st.subheader("上传数据")
    use_sample = st.checkbox("使用示例数据", value=True)
    vcf_file = st.file_uploader("VCF 文件", type=["vcf"])
    report_file = st.file_uploader("体检/化验单 (可选)", type=["txt", "md", "pdf", "png", "jpg"])
    notes = st.text_area("补充说明 (可选)")
    user_query = st.text_input("用户问题", value="结合基因与报告，请给我三条重点建议。")
    submitted = st.form_submit_button("启动链路")

if submitted:
    files: Dict[str, tuple] = {}
    data = {"notes": notes, "user_query": user_query}
    if use_sample and SAMPLE_VCF.exists():
        files["vcf_file"] = ("sample.vcf", SAMPLE_VCF.read_bytes(), "text/plain")
    elif vcf_file is not None:
        files["vcf_file"] = (vcf_file.name, vcf_file.getvalue(), vcf_file.type or "text/plain")
    else:
        st.error("必须提供 VCF 文件或启用示例数据")
        st.stop()

    if use_sample and SAMPLE_REPORT.exists():
        files["report_files"] = ("report.txt", SAMPLE_REPORT.read_bytes(), "text/plain")
    elif report_file is not None:
        files["report_files"] = (report_file.name, report_file.getvalue(), report_file.type or "application/octet-stream")

    try:
        response = requests.post(f"{API_BASE}/pipeline/run", data=data, files=files, timeout=120)
        response.raise_for_status()
    except requests.RequestException as exc:
        st.error(f"调用 Agent Core 失败: {exc}")
        st.stop()

    payload = response.json()
    job_id = payload["job_id"]
    st.success(f"任务 {job_id} 已触发，状态如下：")
    st.json(payload["status"])

    with st.expander("详细结果", expanded=True):
        for component, result in payload.get("results", {}).items():
            st.subheader(component.upper())
            st.code(json.dumps(result, ensure_ascii=False, indent=2), language="json")

    st.info("可使用 `GET /pipeline/{job_id}` 查询最新状态。")
