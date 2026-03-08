from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(slots=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    deepl_api_key: str = os.getenv("DEEPL_API_KEY", "")
    deepl_api_url: str = os.getenv("DEEPL_API_URL", "https://api-free.deepl.com/v2/translate")
    google_translate_api_key: str = os.getenv("GOOGLE_TRANSLATE_API_KEY", "")
    request_timeout_seconds: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "120"))
    translate_retry_attempts: int = int(os.getenv("TRANSLATE_RETRY_ATTEMPTS", "3"))
    translate_retry_backoff_seconds: float = float(os.getenv("TRANSLATE_RETRY_BACKOFF_SECONDS", "1.2"))
    default_cjk_font_path: str = os.getenv("DEFAULT_CJK_FONT_PATH", "")
    # ✓ 新增：使用 PyMuPDF 内置 CJK 字体作为备选
    use_builtin_cjk_font: bool = True


settings = Settings()
