from pathlib import Path
from typing import Final, Literal

# ============================================================
# 基础配置
# ============================================================

# NapCat 正向 WebSocket 地址
# 例如你在 WebUI 里配置的是 127.0.0.1:3001，那么这里就是：
WS_URL: Final[str] = "ws://127.0.0.1:3001/"

# 如果你在 NapCat WebSocket 服务端配置里设置了 token，就填到这里。
# 没设置就保持空字符串。
WS_TOKEN: Final[str] = ""

# 运行模式：
# - "open_only"       只打开链接，不填写
# - "fill_only"       自动填写，但不提交
# - "fill_and_submit" 自动填写并提交
RunMode = Literal["open_only", "fill_only", "fill_and_submit"]
RUN_MODE: Final[RunMode] = "fill_and_submit"

# 固定填写内容
USER_NAME: Final[str] = "猪猪侠"
USER_STUDENT_ID: Final[str] = "777777777777"

# ============================================================
# 监听群配置
# ============================================================

# 为空时：监听所有群（适合前期测试）
# 非空时：只监听这里列出的群号
#
# 示例：
# LISTEN_GROUP_IDS = {123456789, 987654321}
LISTEN_GROUP_IDS: Final[set[int]] = set()

# 群号备注表（只用于日志显示，不参与核心判断）
# 后面你拿到正式 group_id 之后，可以像这样填：
# GROUP_ID_NAME_MAP = {
#     123456789: "计算机2025级硕士研究生",
#     987654321: "测试群",
# }
GROUP_ID_NAME_MAP: Final[dict[int, str]] = {
    666666666: "软件实践"
}

# ============================================================
# 浏览器与页面行为
# ============================================================

# 调试阶段建议 False，能看到浏览器动作。
# 稳定后再改成 True。
HEADLESS: Final[bool] = False

# 页面默认超时（毫秒）
PAGE_TIMEOUT_MS: Final[int] = 30_000

# 页面打开后额外等待的稳定时间（毫秒）
PAGE_SETTLE_MS: Final[int] = 600

# 是否复用持久化浏览器目录
USE_PERSISTENT_BROWSER_PROFILE: Final[bool] = True

# ============================================================
# 队列、重试、重连
# ============================================================

# 任务队列最大长度
QUEUE_MAXSIZE: Final[int] = 100

# 单个表单处理失败后的重试次数
FORM_HANDLE_RETRY: Final[int] = 2

# WebSocket 断线重连间隔（秒）
WS_RECONNECT_DELAY: Final[int] = 3

# ============================================================
# 去重与状态持久化
# ============================================================

# 是否启用持久化去重
# True  表示程序重启后仍记得哪些链接处理过
# False 表示只在本次运行周期内去重
ENABLE_PERSISTENT_DEDUP: Final[bool] = True

# ============================================================
# 路径
# ============================================================

BASE_DIR: Final[Path] = Path(__file__).resolve().parent

LOG_DIR: Final[Path] = BASE_DIR / "logs"
SCREENSHOT_DIR: Final[Path] = BASE_DIR / "screenshots"
PROFILE_DIR: Final[Path] = BASE_DIR / "profiles" / "tencent_docs"
STATE_DIR: Final[Path] = BASE_DIR / "state"

PROCESSED_DB: Final[Path] = STATE_DIR / "processed_urls.json"

# ============================================================
# 业务配置
# ============================================================

# 只处理腾讯文档收集表链接的前缀
ALLOWED_FORM_PREFIXES: Final[tuple[str, ...]] = (
    "https://docs.qq.com/form/page/",
    "http://docs.qq.com/form/page/",
)

# 姓名 / 学号字段识别关键词
# 这里保留在 config.py，是为了以后你想补词时不必改核心逻辑。
NAME_FIELD_KEYWORDS: Final[tuple[str, ...]] = (
    "姓名",
    "学生姓名",
    "姓名（必填）",
    "姓名(必填)",
)

STUDENT_ID_FIELD_KEYWORDS: Final[tuple[str, ...]] = (
    "学号",
    "学生学号",
    "学工号",
)

# 页面关闭/不可提交状态提示词
FORM_CLOSED_TEXTS: Final[tuple[str, ...]] = (
    "已暂停收集",
    "已达收集上限",
    "收集已结束",
    "已结束收集",
    "已停止收集",
    "已截止",
    "提交截止",
    "来晚啦",
)

# 提交成功提示词
FORM_SUCCESS_TEXTS: Final[tuple[str, ...]] = (
    "提交成功",
    "提交完成",
    "已提交",
    "你已提交",
    "提交已完成",
)

# 可能出现的登录提示词
LOGIN_HINT_TEXTS: Final[tuple[str, ...]] = (
    "登录",
    "QQ登录",
    "扫码登录",
    "微信登录",
)

# 常见二次确认按钮文案
COMMON_CONFIRM_TEXTS: Final[tuple[str, ...]] = (
    "确认",
    "确定",
    "继续提交",
    "提交",
)

# 常见弹窗关闭按钮文案
COMMON_POPUP_TEXTS: Final[tuple[str, ...]] = (
    "知道了",
    "我知道了",
    "同意",
    "允许",
    "关闭",
    "继续",
)

# ============================================================
# 工具函数
# ============================================================

VALID_RUN_MODES: Final[set[str]] = {
    "open_only",
    "fill_only",
    "fill_and_submit",
}


def ensure_project_dirs() -> None:
    """确保项目运行所需目录存在。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)


def validate_config() -> None:
    """启动时做一层基础配置校验，尽早暴露错误。"""
    if RUN_MODE not in VALID_RUN_MODES:
        raise ValueError(
            f"无效的 RUN_MODE: {RUN_MODE!r}，必须是 {sorted(VALID_RUN_MODES)} 之一"
        )

    if not WS_URL.startswith(("ws://", "wss://")):
        raise ValueError("WS_URL 必须以 ws:// 或 wss:// 开头")

    if PAGE_TIMEOUT_MS <= 0:
        raise ValueError("PAGE_TIMEOUT_MS 必须大于 0")

    if PAGE_SETTLE_MS < 0:
        raise ValueError("PAGE_SETTLE_MS 不能小于 0")

    if QUEUE_MAXSIZE <= 0:
        raise ValueError("QUEUE_MAXSIZE 必须大于 0")

    if FORM_HANDLE_RETRY < 1:
        raise ValueError("FORM_HANDLE_RETRY 必须大于等于 1")

    if WS_RECONNECT_DELAY < 1:
        raise ValueError("WS_RECONNECT_DELAY 必须大于等于 1")

    if not USER_NAME.strip():
        raise ValueError("USER_NAME 不能为空")

    if not USER_STUDENT_ID.strip():
        raise ValueError("USER_STUDENT_ID 不能为空")

    for group_id in LISTEN_GROUP_IDS:
        if not isinstance(group_id, int):
            raise TypeError(f"LISTEN_GROUP_IDS 中存在非 int 值: {group_id!r}")


__all__ = [
    "WS_URL",
    "WS_TOKEN",
    "RunMode",
    "RUN_MODE",
    "USER_NAME",
    "USER_STUDENT_ID",
    "LISTEN_GROUP_IDS",
    "GROUP_ID_NAME_MAP",
    "HEADLESS",
    "PAGE_TIMEOUT_MS",
    "PAGE_SETTLE_MS",
    "USE_PERSISTENT_BROWSER_PROFILE",
    "QUEUE_MAXSIZE",
    "FORM_HANDLE_RETRY",
    "WS_RECONNECT_DELAY",
    "ENABLE_PERSISTENT_DEDUP",
    "BASE_DIR",
    "LOG_DIR",
    "SCREENSHOT_DIR",
    "PROFILE_DIR",
    "STATE_DIR",
    "PROCESSED_DB",
    "ALLOWED_FORM_PREFIXES",
    "NAME_FIELD_KEYWORDS",
    "STUDENT_ID_FIELD_KEYWORDS",
    "FORM_CLOSED_TEXTS",
    "FORM_SUCCESS_TEXTS",
    "LOGIN_HINT_TEXTS",
    "COMMON_CONFIRM_TEXTS",
    "COMMON_POPUP_TEXTS",
    "VALID_RUN_MODES",
    "ensure_project_dirs",
    "validate_config",
]
