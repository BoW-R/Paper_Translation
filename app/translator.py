from __future__ import annotations

import hashlib
import html
import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from unicodedata import normalize

import requests
from dotenv import dotenv_values
from openai import OpenAI

from .config import settings
from .engines import EngineConfig
from .models import TranslationRequest


# ========== 新增：文本编码修复 ==========
def _clean_text_encoding(text: str) -> str:
    """清理文本编码问题"""
    if not text:
        return ""
    try:
        return text.encode('utf-8', errors='ignore').decode('utf-8')
    except Exception:
        return text


def _fix_garbled_text(text: str) -> str:
    """修复乱码和无效字符"""
    if not text:
        return ""

    try:
        # 规范化 Unicode
        text = normalize('NFKC', text)

        # 移除过多的问号序列
        text = re.sub(r'\?{3,}', '?', text)
        text = re.sub(r'([A-Za-z]+)\?{2,}', r'\1', text)

        # 清理多余空格和换行
        text = re.sub(r'\s+', ' ', text).strip()

        return text
    except Exception:
        return text

@dataclass(slots=True)
class TranslationRuntime:
    cache: dict[str, str] = field(default_factory=dict)
    cache_hits: int = 0


def _build_cache_key(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    glossary_part = "|".join(f"{k}:{v}" for k, v in sorted(req.glossary.items()))
    return f"{cfg.engine_id}::{req.model}::{req.source_lang}->{req.target_lang}::{glossary_part}::{text}"


def _build_glossary_hint(glossary: dict[str, str]) -> str:
    if not glossary:
        return ""
    pairs = "\n".join(f"- {k} => {v}" for k, v in glossary.items())
    return f"\n\n术语强制映射：\n{pairs}\n"


def translate_text_with_logging(
        text: str,
        req: TranslationRequest,
        cfg: EngineConfig,
        runtime: TranslationRuntime | None = None,
        item_index: int = 0,
        total_items: int = 0,
) -> str | None:
    """
    带日志的翻译函数，便于跟踪进度和错误

    Args:
        text: 待翻译文本
        req: 翻译请求
        cfg: 引擎配置
        runtime: 运行时缓存
        item_index: 当前项目索引（用于进度显示）
        total_items: 总项目数

    Returns:
        翻译结果或 None（失败时）
    """
    try:
        progress = f"[{item_index + 1}/{total_items}]" if total_items > 0 else ""
        text_preview = text[:50] + "..." if len(text) > 50 else text

        result = translate_text(text, req, cfg, runtime)
        print(f"✓ {progress} 翻译成功: {text_preview}")
        return result
    except YoudaoRateLimitError as e:
        print(f"✗ {progress} 有道限流失败: {text_preview}")
        return None
    except Exception as e:
        print(f"✗ {progress} 翻译异常: {text_preview} - {str(e)[:50]}")
        return None

def _retry_call(callable_fn):
    """
    重试调用函数，区分处理不同类型错误：
    - YoudaoRateLimitError (411): 使用长延迟重试（最多 5 次）
    - 其他异常: 使用指数退避重试（按 settings 配置）
    """
    rate_limit_attempts = 5  # 速率限制最多重试 5 次
    normal_attempts = max(1, settings.translate_retry_attempts)

    # 第一阶段：处理速率限制
    for attempt in range(rate_limit_attempts):
        try:
            return callable_fn()
        except YoudaoRateLimitError as e:
            if attempt >= rate_limit_attempts - 1:
                # 达到 411 重试上限，返回错误但不中断
                print(f"⚠️  [有道限流] 重试 {rate_limit_attempts} 次后仍失败: {str(e)[:100]}")
                raise

            # 计算等待时间：从 5 秒开始，每次翻倍，最多 60 秒（1分钟）
            wait_time = min(5 * (2 ** attempt), 60)
            print(f"⏳ [有道限流] 第 {attempt + 1}/{rate_limit_attempts} 次重试")
            print(f"   等待 {wait_time} 秒后重试...")
            time.sleep(wait_time)
        except Exception:
            # 其他异常使用标准重试逻辑
            if attempt >= normal_attempts - 1:
                raise
            sleep_s = settings.translate_retry_backoff_seconds * (2 ** attempt)
            print(f"⚠️  翻译异常，{sleep_s} 秒后重试...")
            time.sleep(sleep_s)

    raise RuntimeError("Unexpected retry state")


def _load_dotenv_map() -> dict[str, str]:
    project_root = Path(__file__).resolve().parent.parent
    env_path = project_root / ".env"
    if not env_path.exists():
        return {}
    values = dotenv_values(env_path)
    return {str(k): str(v) for k, v in values.items() if k and v is not None}


def _api_key_from_env(cfg: EngineConfig) -> str:
    if cfg.api_key_env:
        value = os.getenv(cfg.api_key_env, "")
        if value:
            return value
        env_map = _load_dotenv_map()
        dotenv_value = env_map.get(cfg.api_key_env, "")
        if dotenv_value:
            return dotenv_value
    return cfg.api_key


def _api_secret_from_env(cfg: EngineConfig) -> str:
    if cfg.api_secret_env:
        value = os.getenv(cfg.api_secret_env, "")
        if value:
            return value
        env_map = _load_dotenv_map()
        dotenv_value = env_map.get(cfg.api_secret_env, "")
        if dotenv_value:
            return dotenv_value
    return cfg.api_secret


def translate_with_openai(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    api_key = _api_key_from_env(cfg)
    if not api_key:
        raise ValueError(f"Missing API key env: {cfg.api_key_env}")

    if cfg.base_url:
        client = OpenAI(api_key=api_key, base_url=cfg.base_url)
    else:
        client = OpenAI(api_key=api_key)

    system_prompt = (
        "你是专业学术论文翻译助手。"
        "翻译要忠实、术语一致、表达自然。只输出译文正文。"
        "翻译要求：\n"
        "1. 保留原文结构、公式符号、编号、引用标签（如 [12]）\n"
        "2. 保留所有数学公式和符号，不要翻译它们\n"
        "3. 翻译要忠实、术语一致、表达自然\n"
        "4. 对数学变量和符号保持原样\n"
        "5. 只输出译文正文，不输出额外说明\n"
    )
    user_prompt = (
        f"源语言: {req.source_lang}\n"
        f"目标语言: {req.target_lang}\n"
        f"原文:\n{text}\n"
        f"{_build_glossary_hint(req.glossary)}"
    )

    model_name = req.model or cfg.model
    if not model_name:
        raise ValueError("OpenAI engine missing model")

    def _call() -> str:
        # ✓ 修改：确保 enable_thinking 为 false（通义特有参数）
        completion = client.chat.completions.create(
            model=model_name,
            temperature=req.temperature,
            # ✓ 新增：显式禁用思考模式
            extra_body={
                "enable_thinking": False  # 必须为 false
            } if cfg.provider.lower() in {"tongyi", "modelscope_openai"} else {},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = completion.choices[0].message.content or ""
        return content.strip()

    return _retry_call(_call)


def translate_with_deepl(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    api_key = _api_key_from_env(cfg)
    if not api_key:
        raise ValueError(f"Missing API key env: {cfg.api_key_env}")

    endpoint = cfg.endpoint or settings.deepl_api_url
    payload = {
        "text": [text],
        "source_lang": req.source_lang.upper(),
        "target_lang": req.target_lang.upper(),
    }
    headers = {cfg.auth_header: f"{cfg.auth_prefix}{api_key}"}

    def _call() -> str:
        response = requests.post(
            endpoint,
            data=payload,
            headers=headers,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        return str(data["translations"][0]["text"])

    return _retry_call(_call)


def translate_with_google(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    api_key = _api_key_from_env(cfg)
    if not api_key:
        raise ValueError(f"Missing API key env: {cfg.api_key_env}")

    url = "https://translation.googleapis.com/language/translate/v2"
    params = {"key": api_key}
    payload = {
        "q": text,
        "source": req.source_lang.lower(),
        "target": req.target_lang.lower(),
        "format": "text",
    }

    def _call() -> str:
        response = requests.post(
            url,
            params=params,
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload),
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        translated = data["data"]["translations"][0]["translatedText"]
        return html.unescape(str(translated))

    return _retry_call(_call)

class YoudaoRateLimitError(Exception):
    """有道 API 速率限制异常"""
    pass

def _youdao_truncate(text: str) -> str:
    if len(text) <= 20:
        return text
    return text[:10] + str(len(text)) + text[-10:]


def _to_youdao_lang(code: str) -> str:
    c = code.strip().lower()
    mapping = {
        "zh": "zh-CHS",
        "zh-cn": "zh-CHS",
        "zh-hans": "zh-CHS",
        "zh-hant": "zh-CHT",
        "zh-tw": "zh-CHT",
        "auto": "auto",
        "en": "en",
        "ja": "ja",
        "ko": "ko",
        "fr": "fr",
        "de": "de",
        "ru": "ru",
        "es": "es",
        "pt": "pt",
        "it": "it",
    }
    return mapping.get(c, c)


def translate_with_youdao(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    endpoint = cfg.endpoint or "https://openapi.youdao.com/api"

    app_key = _api_key_from_env(cfg)
    app_secret = _api_secret_from_env(cfg)
    if not app_key or not app_secret:
        raise ValueError("Youdao requires app_key and app_secret (prefer env vars)")

    salt = str(uuid.uuid4())
    curtime = str(int(time.time()))
    sign_str = f"{app_key}{_youdao_truncate(text)}{salt}{curtime}{app_secret}"
    sign = hashlib.sha256(sign_str.encode("utf-8")).hexdigest()

    source_lang = _to_youdao_lang(req.source_lang)
    target_lang = _to_youdao_lang(req.target_lang)

    def _build_payload(from_lang: str) -> dict[str, str]:
        return {
            "q": text,
            "from": from_lang,
            "to": target_lang,
            "appKey": app_key,
            "salt": salt,
            "sign": sign,
            "signType": "v3",
            "curtime": curtime,
        }

    def _extract_translation(data: dict[str, Any]) -> str:
        if "translation" in data and isinstance(data["translation"], list):
            return "\n".join(str(x) for x in data["translation"])
        if "translation" in data:
            return str(data["translation"])
        raise ValueError(f"Youdao API missing translation field: {data}")

    def _call() -> str:
        primary_payload = _build_payload(source_lang)
        response = requests.post(
            endpoint,
            data=primary_payload,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()

        error_code = str(data.get("errorCode", "0"))
        if error_code == "0":
            return _extract_translation(data)

        # ✓ 修改1：411 错误单独捕获，抛出专用异常
        if error_code == "411":
            raise YoudaoRateLimitError(
                f"Youdao API rate limit exceeded (errorCode: 411). Response: {data}"
            )

        if error_code != "0" and source_lang != "auto":
            # 其他错误时尝试 auto 降级
            fallback_payload = _build_payload("auto")
            fallback_response = requests.post(
                endpoint,
                data=fallback_payload,
                timeout=settings.request_timeout_seconds,
            )
            fallback_response.raise_for_status()
            fallback_data = fallback_response.json()
            fallback_code = str(fallback_data.get("errorCode", "0"))

            # ✓ 修改2：降级后也检查 411
            if fallback_code == "411":
                raise YoudaoRateLimitError(
                    f"Youdao API rate limit exceeded after fallback (errorCode: 411). Response: {fallback_data}"
                )

            if fallback_code == "0":
                return _extract_translation(fallback_data)
            raise ValueError(
                f"Youdao API error after auto fallback: errorCode={fallback_code}, response={fallback_data}"
            )

        raise ValueError(f"Youdao API error: errorCode={error_code}, response={data}")

    return _retry_call(_call)


def translate_with_custom_http(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    if not cfg.endpoint:
        raise ValueError(f"Custom HTTP engine '{cfg.engine_id}' missing endpoint")

    headers: dict[str, str] = {"Content-Type": "application/json"}
    api_key = _api_key_from_env(cfg)
    if cfg.api_key_env and api_key:
        headers[cfg.auth_header] = f"{cfg.auth_prefix}{api_key}"

    payload: dict[str, Any] = {
        cfg.source_lang_field: req.source_lang,
        cfg.target_lang_field: req.target_lang,
        cfg.text_field: text,
        cfg.temperature_field: req.temperature,
        "model": req.model or cfg.model,
        "glossary": req.glossary,
    }

    def _call() -> str:
        response = requests.post(
            cfg.endpoint,
            headers=headers,
            data=json.dumps(payload),
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        if "translated_text" in data:
            value = data["translated_text"]
            if isinstance(value, list):
                return "\n".join(str(x) for x in value)
            return str(value)

        if "translation" in data:
            value = data["translation"]
            if isinstance(value, list):
                return "\n".join(str(x) for x in value)
            return str(value)

        if "text" in data:
            value = data["text"]
            if isinstance(value, list):
                return "\n".join(str(x) for x in value)
            return str(value)

        if isinstance(data.get("data"), dict):
            nested = data["data"]
            if "translated_text" in nested:
                value = nested["translated_text"]
                if isinstance(value, list):
                    return "\n".join(str(x) for x in value)
                return str(value)
            if "translation" in nested:
                value = nested["translation"]
                if isinstance(value, list):
                    return "\n".join(str(x) for x in value)
                return str(value)
            if "text" in nested:
                value = nested["text"]
                if isinstance(value, list):
                    return "\n".join(str(x) for x in value)
                return str(value)

        if "errorCode" in data:
            raise ValueError(f"Custom HTTP API error: errorCode={data['errorCode']}, response={data}")

        raise ValueError(f"Custom HTTP response must include translated_text/translation/text, got: {data}")

    return _retry_call(_call)


def translate_text(
    text: str,
    req: TranslationRequest,
    cfg: EngineConfig,
    runtime: TranslationRuntime | None = None,
) -> str:
    key = _build_cache_key(text, req, cfg)
    if runtime and key in runtime.cache:
        runtime.cache_hits += 1
        return runtime.cache[key]

    provider = cfg.provider.lower()
    if provider in {"openai", "tongyi", "modelscope_openai"}:
        translated = translate_with_openai(text, req, cfg)
    elif provider == "deepl":
        translated = translate_with_deepl(text, req, cfg)
    elif provider == "google":
        translated = translate_with_google(text, req, cfg)
    elif provider == "youdao":
        translated = translate_with_youdao(text, req, cfg)
    elif provider == "custom_http":
        translated = translate_with_custom_http(text, req, cfg)
    else:
        raise ValueError(f"Unsupported provider: {cfg.provider}")

    if runtime is not None:
        runtime.cache[key] = translated
    return translated
