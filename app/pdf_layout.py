from __future__ import annotations

import os
import re
from dataclasses import dataclass
from unicodedata import normalize

try:
    import fitz  # PyMuPDF old import style
except ModuleNotFoundError:  # pragma: no cover
    import pymupdf as fitz  # PyMuPDF new import alias

from .config import settings
from .models import TextBlock


@dataclass(slots=True)
class PageLayout:
    page_index: int
    width: float
    height: float
    blocks: list[TextBlock]


def _get_cjk_fontname() -> str:
    """
    获取 CJK 字体名称
    优先级：自定义字体 > 系统字体 > 内置字体
    """
    # 检查自定义字体
    if settings.default_cjk_font_path and os.path.exists(settings.default_cjk_font_path):
        return "custom_cjk"

    # 尝试系统中常见的中文字体
    # Windows
    if os.name == 'nt':
        common_fonts = [
            "C:\\Windows\\Fonts\\simsun.ttc",  # 宋体
            "C:\\Windows\\Fonts\\SimHei.ttf",  # 黑体
            "C:\\Windows\\Fonts\\msyh.ttc",  # 微软雅黑
        ]
        for font_path in common_fonts:
            if os.path.exists(font_path):
                return font_path

    # 内置字体（PyMuPDF 内置中文字体）
    # 使用 PyMuPDF 的内置 CJK 字体
    return "china-s"  # PyMuPDF 内置简体中文字体

# ========== 新增：编码修复函数 ==========
def _clean_text_encoding(text: str) -> str:
    """
    清理从 PDF 提取的文本编码问题
    处理 PyMuPDF 可能产生的字符解码错误
    """
    if not text:
        return ""

    try:
        # 1. 尝试 UTF-8 重新编码
        cleaned = text.encode('utf-8', errors='ignore').decode('utf-8')

        # 2. 规范化 Unicode（处理组合字符等）
        cleaned = normalize('NFKC', cleaned)

        # 3. 移除无效的 BOM 和控制字符
        cleaned = cleaned.replace('\ufeff', '')  # BOM 字符
        cleaned = ''.join(ch for ch in cleaned if not (ord(ch) < 32 and ch not in '\t\n\r'))

        return cleaned.strip()
    except Exception as e:
        print(f"⚠️  编码清理异常: {e}")
        return text


def _fix_garbled_text(text: str) -> str:
    """
    修复乱码文本：移除过多问号和无意义字符序列
    """
    if not text:
        return ""

    try:
        # 1. 移除连续 3 个以上的问号
        text = re.sub(r'\?{3,}', '?', text)

        # 2. 移除 MIMO????? 这样的模式
        text = re.sub(r'([A-Za-z]+)\?{2,}', r'\1', text)

        # 3. 清理多余空格和换行
        text = re.sub(r'\s+', ' ', text)

        return text.strip()
    except Exception as e:
        print(f"⚠️  乱码修复异常: {e}")
        return text

def _is_reference_like(text: str) -> bool:
    """检测是否是参考文献标记"""
    t = text.strip()
    if not t:
        return False
    if t.lower().startswith("references"):
        return True
    if re.match(r"^\[(\d+)\]", t):
        return True
    return False


def _is_pure_formula(text: str) -> bool:
    """
    检测是否是纯公式（应该被跳过翻译）

    标准：
    1. 主要由数学符号、数字、变量组成
    2. 几乎没有英文单词（除了常见的数学变量名）
    3. 不包含句子结构（如冠词、连接词等）
    """
    t = text.strip()
    if not t:
        return False

    # 特殊模式：纯公式行
    # 例如：x = y + z  或  (1)  或  where x is ...

    # 1. 检查是否是纯数学表达式（只含数字、括号、运算符、希腊字母）
    math_pattern = r'^[\d\s\(\)\[\]\{\}=\+\-\*/\^\.,:;∑∫√λ∞μσπαβγδΔ∈∉∪∩⊂⊃⊆⊇]+$'
    if re.match(math_pattern, t):
        return True

    # 2. 主要是数学符号组成
    math_symbols = "=∑∫√λ∞μσπαβγδΔ()+−×÷^[]{}.,∈∉∪∩"
    math_symbol_count = sum(1 for ch in t if ch in math_symbols)
    total_chars = len(t)

    # 如果超过 70% 是数学符号
    if total_chars > 5 and math_symbol_count / total_chars > 0.7:
        return True

    # 3. 非常短的行（< 10 个字符）且包含数学符号
    if len(t) < 10 and any(s in t for s in "=∑∫√λ∞"):
        # 但排除一些有意义的短语
        if not any(word in t.lower() for word in ["is", "are", "be", "where", "such", "then", "if"]):
            return True

    # 4. 只有一两个单词 + 大量数学符号
    words = re.findall(r'\b[a-zA-Z]+\b', t)
    if len(words) <= 2 and len(t) > 5:
        math_parts = sum(1 for ch in t if ch in "=∑∫√λ∞()[]{}+−×÷^")
        if math_parts > len(t) / 2:
            return True

    return False


def _is_likely_translatable(text: str) -> bool:
    """
    判断文本是否应该被翻译
    ✓ 改进：排除纯公式，但保留包含文字+公式的段落
    """
    stripped = text.strip()
    if not stripped:
        return False

    # 纯数字不翻译
    digits = sum(ch.isdigit() for ch in stripped)
    alpha = sum(ch.isalpha() for ch in stripped)
    if alpha == 0 and digits > 0:
        return False

    # ✓ 新增：检查是否是纯公式
    if _is_pure_formula(stripped):
        return False

    return True


def extract_layout(pdf_path: str) -> list[PageLayout]:
    """
    从 PDF 提取版面布局，并正确处理文本编码
    """
    doc = fitz.open(pdf_path)
    layouts: list[PageLayout] = []

    for page_index, page in enumerate(doc):
        page_dict = page.get_text("dict")
        blocks: list[TextBlock] = []

        for block_index, block in enumerate(page_dict.get("blocks", [])):
            if "lines" not in block:
                continue

            lines = []
            for line in block["lines"]:
                # ✓ 修改1：提取文本时立即清理编码
                spans_text = "".join(span.get("text", "") for span in line.get("spans", []))
                spans_text = _clean_text_encoding(spans_text)

                if spans_text.strip():
                    lines.append(spans_text)

            text = "\n".join(lines).strip()
            if not text:
                continue

            # ✓ 修改2：对合并后的文本再次清理
            text = _clean_text_encoding(text)
            text = _fix_garbled_text(text)

            bbox = tuple(block.get("bbox", (0.0, 0.0, 0.0, 0.0)))
            translatable = _is_likely_translatable(text)

            # ✓ 调试：打印跳过的段落
            if not translatable:
                print(f"⏭️  跳过不可翻译: {text[:60]}...")

            blocks.append(
                TextBlock(
                    page_index=page_index,
                    block_index=block_index,
                    bbox=(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])),
                    text=text,
                    is_translatable=translatable,
                )
            )

        rect = page.rect
        layouts.append(
            PageLayout(
                page_index=page_index,
                width=float(rect.width),
                height=float(rect.height),
                blocks=blocks,
            )
        )

    doc.close()
    return layouts


def _fit_textbox_fontsize(
    page: fitz.Page,
    rect: fitz.Rect,
    text: str,
    fontname: str,
    fontfile: str | None,
    min_size: float = 6.0,
    max_size: float = 11.0,
) -> float:
    size = max_size
    while size >= min_size:
        try:
            rc = page.insert_textbox(
                rect,
                text,
                fontsize=size,
                fontname=fontname,
                fontfile=fontfile,
                color=(0, 0, 0),
                align=fitz.TEXT_ALIGN_LEFT,
                overlay=True,
                render_mode=3,
            )
            if rc >= 0:
                return size
        except Exception as e:
            print(f"⚠️  字体渲染错误 (大小 {size}): {e}")
        size -= 0.5
    return min_size


def render_translated_pdf(
        source_pdf_path: str,
        output_pdf_path: str,
        layouts: list[PageLayout],
        translated_texts: dict[tuple[int, int], str],
        skip_reference_like_blocks: bool = True,
        skip_equation_like_blocks: bool = True,
        cjk_font_path: str | None = None,
) -> str:
    """
    渲染翻译后的 PDF
    ✓ 改进：自动获取合适的 CJK 字体
    """
    doc = fitz.open(source_pdf_path)

    # ✓ 关键改进：获取可用的 CJK 字体
    resolved_font_path = cjk_font_path or settings.default_cjk_font_path

    # 确定字体名称和路径
    if resolved_font_path and os.path.exists(resolved_font_path):
        fontname = "custom_cjk"
        fontfile = resolved_font_path
    else:
        # 自动选择最佳字体
        fontname = _get_cjk_fontname()
        # 如果是系统字体或内置字体，直接使用字体名
        if fontname.endswith((".ttf", ".ttc")):
            fontfile = fontname
            fontname = os.path.splitext(os.path.basename(fontname))[0]
        else:
            # 内置字体（如 "china-s"）
            fontfile = None

    print(f"📝 使用字体: {fontname} (文件: {fontfile or '内置'})")

    for layout in layouts:
        page = doc[layout.page_index]

        for block in layout.blocks:
            key = (block.page_index, block.block_index)
            translated = translated_texts.get(key)
            if not translated:
                continue

            if skip_reference_like_blocks and _is_reference_like(block.text):
                continue
            if skip_equation_like_blocks and _is_pure_formula(block.text):
                continue

            x0, y0, x1, y1 = block.bbox
            rect = fitz.Rect(x0, y0, x1, y1)

            # 用白色覆盖原始文本
            page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1), overlay=True)

            # 插入翻译文本
            fitted_size = _fit_textbox_fontsize(
                page=page,
                rect=rect,
                text=translated,
                fontname=fontname,
                fontfile=fontfile,
            )
            try:
                page.insert_textbox(
                    rect,
                    translated,
                    fontsize=fitted_size,
                    fontname=fontname,
                    fontfile=fontfile,
                    color=(0, 0, 0),
                    align=fitz.TEXT_ALIGN_LEFT,
                )
            except Exception as e:
                print(f"⚠️  文本插入失败: {str(e)[:100]}")

    doc.save(output_pdf_path)
    doc.close()
    return output_pdf_path