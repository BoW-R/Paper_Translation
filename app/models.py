from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TextBlock:
    page_index: int
    block_index: int
    bbox: tuple[float, float, float, float]
    text: str
    is_translatable: bool = True


@dataclass(slots=True)
class TranslationRequest:
    source_lang: str
    target_lang: str
    engine: str
    model: str
    glossary: dict[str, str]
    temperature: float = 0.0
    skip_reference_like_blocks: bool = True
    skip_equation_like_blocks: bool = True


@dataclass(slots=True)
class TranslationResult:
    source_text: str
    translated_text: str
    engine: str
    page_index: int
    block_index: int


@dataclass(slots=True)
class TranslationStats:
    total_blocks: int
    translated_blocks: int
    skipped_blocks: int
    cached_hits: int


@dataclass(slots=True)
class DocumentTranslationResult:
    translated_pdf_path: str
    translated_blocks: list[TranslationResult]
    stats: TranslationStats
