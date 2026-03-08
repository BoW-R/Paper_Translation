from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from .engines import EngineConfig
from .models import DocumentTranslationResult, TranslationRequest, TranslationResult, TranslationStats
from .pdf_layout import _is_pure_formula, _is_reference_like, extract_layout, render_translated_pdf
from .translator import TranslationRuntime, translate_text


def _safe_output_path(input_pdf_path: str, suffix: str = "_translated") -> str:
    path = Path(input_pdf_path)
    return str(path.with_name(f"{path.stem}{suffix}.pdf"))


def _should_skip_block(text: str, req: TranslationRequest) -> bool:
    """检查是否应该跳过这个文本块"""
    if req.skip_reference_like_blocks and _is_reference_like(text):
        return True
    if req.skip_equation_like_blocks and _is_pure_formula(text):
        # ✓ 改进：只跳过纯公式，不跳过含有文字的段落
        return True
    return False


def _extract_text_and_formula(text: str) -> tuple[str, str]:
    """
    从混合内容中分离文字和公式

    返回：(可翻译部分, 公式部分)
    例如：
    输入：The efficiency is η = P_out/P_in, where P_out is output.
    返回：("The efficiency is , where  is output.", "η = P_out/P_in")
    """
    # 匹配孤立的公式表达式
    # 模式：数学符号序列（包含 = 或其他符号）

    # 提取像 "η = P_out/P_in" 这样的公式
    formula_pattern = r'[a-zA-Z_μσπαβγδλ∞∑∫]+\s*[=+\-*/^]\s*[a-zA-Z_0-9μσπαβγδλ∞∑∫\(\)\[\]]*'
    formulas = re.findall(formula_pattern, text)

    text_without_formula = text
    for formula in formulas:
        text_without_formula = text_without_formula.replace(formula, f"[FORMULA]")

    return text_without_formula, " | ".join(formulas) if formulas else ""


def _translate_preserving_formulas(
        text: str,
        req: TranslationRequest,
        cfg: EngineConfig,
        runtime: TranslationRuntime | None = None,
) -> str:
    """
    翻译文本，保留公式
    ✓ 新增：处理含有公式的混合段落
    """
    # 如果是纯公式，不翻译
    if _is_pure_formula(text):
        return text

    # 检查是否包含公式
    if any(s in text for s in ["=", "∑", "∫", "√", "λ", "∞"]):
        # 提示 AI 保留公式
        text_with_hint = (
            f"{text}\n\n"
            "[IMPORTANT: Keep all mathematical formulas and symbols unchanged in the translation. "
            "Only translate the descriptive text.]"
        )
        translated = translate_text(text_with_hint, req, cfg, runtime)

        # 清理掉提示内容
        translated = re.sub(r'\[IMPORTANT:.*?\]', '', translated, flags=re.DOTALL).strip()
        return translated

    # 普通文本翻译
    return translate_text(text, req, cfg, runtime)


def translate_pdf_preserve_layout(
        pdf_path: str,
        req: TranslationRequest,
        engine_config: EngineConfig,
        output_pdf_path: str | None = None,
        min_text_length: int = 2,
        cjk_font_path: str | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
) -> DocumentTranslationResult:
    """翻译 PDF 并保留原始排版"""
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    layouts = extract_layout(pdf_path)

    translatable_candidates = 0
    for layout in layouts:
        for block in layout.blocks:
            source_text = block.text.strip()
            if block.is_translatable and len(source_text) >= min_text_length and not _should_skip_block(source_text,
                                                                                                        req):
                translatable_candidates += 1

    runtime = TranslationRuntime()
    translated_results: list[TranslationResult] = []
    translated_map: dict[tuple[int, int], str] = {}

    done = 0
    for layout in layouts:
        for block in layout.blocks:
            source_text = block.text.strip()
            if not block.is_translatable or len(source_text) < min_text_length:
                continue
            if _should_skip_block(source_text, req):
                print(f"⏭️  跳过 [{done + 1}/{translatable_candidates}]: {source_text[:50]}...")
                continue

            print(f"[{done + 1}/{translatable_candidates}] 翻译: {source_text[:60]}...")

            # ✓ 改进：使用新的翻译函数，支持公式保留
            translated_text = _translate_preserving_formulas(
                source_text, req, cfg=engine_config, runtime=runtime
            )

            translated_map[(block.page_index, block.block_index)] = translated_text
            translated_results.append(
                TranslationResult(
                    source_text=source_text,
                    translated_text=translated_text,
                    engine=req.engine,
                    page_index=block.page_index,
                    block_index=block.block_index,
                )
            )
            done += 1
            if progress_callback is not None:
                progress_callback(done, translatable_candidates)

    output_path = output_pdf_path or _safe_output_path(pdf_path)
    render_translated_pdf(
        source_pdf_path=pdf_path,
        output_pdf_path=output_path,
        layouts=layouts,
        translated_texts=translated_map,
        skip_reference_like_blocks=req.skip_reference_like_blocks,
        skip_equation_like_blocks=req.skip_equation_like_blocks,
        cjk_font_path=cjk_font_path,
    )

    total_blocks = sum(len(layout.blocks) for layout in layouts)
    stats = TranslationStats(
        total_blocks=total_blocks,
        translated_blocks=len(translated_results),
        skipped_blocks=max(0, total_blocks - len(translated_results)),
        cached_hits=runtime.cache_hits,
    )

    return DocumentTranslationResult(
        translated_pdf_path=output_path,
        translated_blocks=translated_results,
        stats=stats,
    )