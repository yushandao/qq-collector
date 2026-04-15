import logging
import sys
from pathlib import Path

from config import LOG_DIR, ensure_project_dirs


def setup_logger(log_file_name: str = "collector.log") -> None:
    """
    初始化全局日志。

    特性：
    - 同时输出到控制台和日志文件
    - 重复调用时会先清空旧 handler，避免重复打印
    - 自动确保 logs/ 目录存在
    """
    ensure_project_dirs()

    log_file_path: Path = LOG_DIR / log_file_name

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)


__all__ = [
    "setup_logger",
]