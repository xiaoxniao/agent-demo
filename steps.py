"""大模型调用、重试和模型输出解析。"""

import json
import logging
import re
import time
from typing import Any

from openai import OpenAI, OpenAIError

import prompts


LOGGER = logging.getLogger(__name__)
MAX_RETRIES = 3


def create_client(api_key: str, base_url: str, timeout: float = 60.0) -> OpenAI:
    """创建 DeepSeek 的 OpenAI 兼容客户端。"""
    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
        max_retries=0,
    )


def call_llm(
    client: OpenAI,
    messages: list[dict],
    state: dict[str, Any],
    max_tokens: int = 3000,
) -> str:
    """调用模型，失败后最多重试 3 次并指数退避。"""
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        state["api_calls"] += 1
        try:
            response = client.chat.completions.create(
                model=state["model"],
                messages=messages,
                temperature=0.8,
                max_tokens=max_tokens,
            )
            content = (response.choices[0].message.content or "").strip()
            if not content:
                raise ValueError("模型返回了空内容")
            return content
        except (OpenAIError, ValueError) as exc:
            last_error = exc
            if attempt == MAX_RETRIES:
                break
            delay = 2**attempt
            LOGGER.warning(
                "API 调用失败：%s；%s 秒后重试（%s/%s）",
                exc,
                delay,
                attempt + 1,
                MAX_RETRIES,
            )
            time.sleep(delay)
    raise RuntimeError(f"API 调用连续失败：{last_error}") from last_error


def generate_topics(client: OpenAI, keyword: str, state: dict[str, Any]) -> list[dict]:
    """生成并校验 5 个选题。"""
    raw = call_llm(client, prompts.topic_analysis_messages(keyword), state)
    return parse_topics(raw)


def parse_topics(content: str) -> list[dict]:
    """解析模型返回的 JSON 选题列表。"""
    cleaned = content.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError("选题结果不是有效 JSON") from None
        data = json.loads(match.group(0))
    topics = data.get("topics") if isinstance(data, dict) else data
    if not isinstance(topics, list) or len(topics) != 5:
        raise ValueError("选题结果必须恰好包含 5 个选题")
    return [normalize_topic(item, index) for index, item in enumerate(topics, 1)]


def normalize_topic(item: Any, index: int) -> dict:
    """规范化单个选题并检查必填字段。"""
    if not isinstance(item, dict):
        raise ValueError(f"第 {index} 个选题格式错误")
    topic = {
        "title": str(item.get("title") or "").strip(),
        "angle": str(item.get("angle") or "").strip(),
        "audience": str(item.get("audience") or "").strip(),
        "reason": str(item.get("reason") or "").strip(),
    }
    if not all(topic.values()):
        raise ValueError(f"第 {index} 个选题缺少必填字段")
    return topic


def generate_copy(
    client: OpenAI,
    topic: dict,
    state: dict[str, Any],
    previous_copy: str = "",
) -> str:
    """生成新媒体文案。"""
    messages = prompts.copywriting_messages(topic, previous_copy)
    return call_llm(client, messages, state, max_tokens=4000)


def generate_script(
    client: OpenAI,
    topic: dict,
    copy: str,
    state: dict[str, Any],
    previous_script: str = "",
) -> str:
    """基于文案生成 60 秒短视频脚本。"""
    messages = prompts.script_messages(topic, copy, previous_script)
    return call_llm(client, messages, state, max_tokens=3000)
