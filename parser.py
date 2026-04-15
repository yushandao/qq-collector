import re
from typing import Any

from config import ALLOWED_FORM_PREFIXES


FORM_URL_RE = re.compile(r"https?://docs\.qq\.com/form/page/[A-Za-z0-9_-]+")


def normalize_url(url: str) -> str:
    """
    清洗链接尾部常见的中文/英文标点，避免从群消息中提取出的链接带脏字符。
    """
    cleaned = url.strip()
    while cleaned and cleaned[-1] in ".,，。;；)）]】>}》":
        cleaned = cleaned[:-1]
    return cleaned


def extract_text_from_event(event: dict[str, Any]) -> str:
    """
    从 NapCat / OneBot v11 的消息事件中尽量提取可读文本。

    兼容两类常见结构：
    1. raw_message 是完整字符串
    2. message 是字符串或消息段数组
    """
    parts: list[str] = []

    raw_message = event.get("raw_message")
    if isinstance(raw_message, str) and raw_message.strip():
        parts.append(raw_message)

    message = event.get("message")
    if isinstance(message, str) and message.strip():
        parts.append(message)
    elif isinstance(message, list):
        for seg in message:
            if not isinstance(seg, dict):
                continue

            data = seg.get("data", {})
            if not isinstance(data, dict):
                continue

            for value in data.values():
                if isinstance(value, (str, int, float)):
                    text = str(value).strip()
                    if text:
                        parts.append(text)

    # 去掉空白项，并用换行拼起来，便于保留消息整体语义
    lines = [x.strip() for x in parts if x and x.strip()]
    return "\n".join(lines)


def extract_form_links(text: str) -> list[str]:
    """
    从文本中提取腾讯文档收集表链接，并做：
    - 尾部清洗
    - 前缀过滤
    - 保序去重
    """
    if not text:
        return []

    matches = FORM_URL_RE.findall(text)
    normalized = [normalize_url(url) for url in matches]

    filtered = [
        url for url in normalized
        if url.startswith(ALLOWED_FORM_PREFIXES)
    ]

    # 保留原始顺序去重
    return list(dict.fromkeys(filtered))


def parse_event_to_form_links(event: dict[str, Any]) -> tuple[str, list[str]]:
    """
    一步完成：
    - 从事件提取文本
    - 从文本提取表单链接

    返回：
    - text: 提取到的原始可读文本
    - links: 腾讯文档收集表链接列表
    """
    text = extract_text_from_event(event)
    links = extract_form_links(text)
    return text, links


__all__ = [
    "FORM_URL_RE",
    "normalize_url",
    "extract_text_from_event",
    "extract_form_links",
    "parse_event_to_form_links",
]