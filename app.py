from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from app.engines import load_engine_configs
from app.models import TranslationRequest
from app.service import translate_pdf_preserve_layout


st.set_page_config(page_title="论文PDF排版翻译", layout="wide")
st.title("论文翻译工具")

try:
    engine_configs = load_engine_configs()
except Exception as exc:
    st.error(f"加载引擎配置失败: {exc}")
    st.stop()

engine_items = list(engine_configs.values())
engine_label_map = {f"{cfg.display_name} ({cfg.engine_id})": cfg.engine_id for cfg in engine_items}

uploaded_file = st.file_uploader("上传论文 PDF", type=["pdf"])

col1, col2, col3 = st.columns(3)
with col1:
    source_lang = st.text_input("源语言代码", value="EN")
with col2:
    target_lang = st.text_input("目标语言代码", value="ZH")
with col3:
    selected_label = st.selectbox("翻译引擎", options=list(engine_label_map.keys()), index=0)

selected_engine_id = engine_label_map[selected_label]
selected_engine_cfg = engine_configs[selected_engine_id]
model = selected_engine_cfg.model or ""
temperature = st.slider("温度", min_value=0.0, max_value=1.0, step=0.1, value=0.0)

with st.expander("翻译与版面策略", expanded=True):
    c1, c2, c3 = st.columns(3)
    with c1:
        skip_reference_like_blocks = st.checkbox("跳过参考文献风格块", value=True)
    with c2:
        skip_equation_like_blocks = st.checkbox("跳过公式风格块", value=True)
    with c3:
        min_text_length = st.number_input("最小翻译文本长度", min_value=1, max_value=50, value=2)

    # 在字体选择区域添加说明
    cjk_font_path = st.text_input(
        "中文字体路径（可选，留空使用系统或内置字体）",
        value="",
        help="指定中文字体 TTF/TTC 文件路径。如果留空，将自动检测系统字体。\n"
             "C:\\Windows\\Fonts\\simsun.ttc"
    )

st.caption("术语表 JSON（可选），格式示例：{\"massive MIMO\": \"大规模MIMO\"}")
glossary_raw = st.text_area("术语表 JSON", value="{}", height=100)

csv_file = st.file_uploader("术语表 CSV（可选，列名需含 source,target）", type=["csv"])

if st.button("开始翻译并导出 PDF", type="primary", disabled=uploaded_file is None):
    try:
        glossary = json.loads(glossary_raw.strip() or "{}")
        if not isinstance(glossary, dict):
            raise ValueError("术语表必须是 JSON 对象")
    except Exception as exc:
        st.error(f"术语表 JSON 解析失败: {exc}")
        st.stop()

    if csv_file is not None:
        try:
            df = pd.read_csv(csv_file)
            if "source" not in df.columns or "target" not in df.columns:
                raise ValueError("CSV 必须包含 source,target 两列")
            csv_glossary = {str(row["source"]): str(row["target"]) for _, row in df.iterrows()}
            glossary.update(csv_glossary)
        except Exception as exc:
            st.error(f"术语 CSV 解析失败: {exc}")
            st.stop()

    req = TranslationRequest(
        source_lang=source_lang,
        target_lang=target_lang,
        engine=selected_engine_id,
        model=model,
        glossary=glossary,
        temperature=temperature,
        skip_reference_like_blocks=skip_reference_like_blocks,
        skip_equation_like_blocks=skip_equation_like_blocks,
    )

    progress = st.progress(0.0)
    progress_text = st.empty()

    def _on_progress(done: int, total: int) -> None:
        ratio = (done / total) if total > 0 else 1.0
        progress.progress(ratio)
        progress_text.info(f"翻译进度：{done}/{total}")

    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = Path(tmpdir) / uploaded_file.name
        input_path.write_bytes(uploaded_file.getbuffer())

        with st.spinner("正在翻译并重建 PDF 排版，请稍候..."):
            try:
                result = translate_pdf_preserve_layout(
                    str(input_path),
                    req,
                    engine_config=selected_engine_cfg,
                    min_text_length=int(min_text_length),
                    cjk_font_path=cjk_font_path.strip() or None,
                    progress_callback=_on_progress,
                )
            except Exception as exc:
                st.error(f"翻译失败: {exc}")
                st.stop()

        out_path = Path(result.translated_pdf_path)
        st.success(f"完成，共翻译 {len(result.translated_blocks)} 个文本块")

        st.metric("总文本块", result.stats.total_blocks)
        c4, c5, c6 = st.columns(3)
        c4.metric("已翻译", result.stats.translated_blocks)
        c5.metric("跳过", result.stats.skipped_blocks)
        c6.metric("缓存命中", result.stats.cached_hits)

        st.download_button(
            label="下载翻译后的 PDF",
            data=out_path.read_bytes(),
            file_name=f"{Path(uploaded_file.name).stem}_translated.pdf",
            mime="application/pdf",
        )

        with st.expander("查看部分翻译结果"):
            for item in result.translated_blocks[:20]:
                st.markdown(f"**Page {item.page_index + 1} / Block {item.block_index}**")
                st.write("原文:", item.source_text)
                st.write("译文:", item.translated_text)
                st.divider()
