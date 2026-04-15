from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

RunResultStatus = Literal[
    "success",
    "closed",
    "already_submitted",
    "login_required",
    "fill_failed",
    "submit_failed",
    "skipped",
    "error",
]


@dataclass(slots=True)
class FormTask:
    """
    表单处理任务。

    字段说明：
    - url: 腾讯文档收集表链接
    - group_id: 群号
    - message_id: NapCat 消息 ID，可能为空
    - raw_text: 原始消息文本，便于日志和排障
    """

    url: str
    group_id: int
    message_id: Optional[int]
    raw_text: str


@dataclass(slots=True)
class FormHandleResult:
    """
    单个表单任务的处理结果。

    字段说明：
    - success: 是否处理成功
    - status: 结果状态，供日志和上层调度判断
    - detail: 详细说明
    - screenshot_path: 相关截图路径，失败排障时有用
    """

    success: bool
    status: RunResultStatus
    detail: str = ""
    screenshot_path: Optional[Path] = None


__all__ = [
    "RunResultStatus",
    "FormTask",
    "FormHandleResult",
]