import json
import logging
from pathlib import Path

from config import ENABLE_PERSISTENT_DEDUP, PROCESSED_DB, ensure_project_dirs


class DedupStore:
    """
    已处理表单链接去重存储。

    功能：
    - 支持内存去重
    - 可选持久化到 state/processed_urls.json
    - 程序重启后可继续记住已处理链接
    """

    def __init__(
        self,
        db_path: Path = PROCESSED_DB,
        enabled: bool = ENABLE_PERSISTENT_DEDUP,
    ) -> None:
        self.db_path = db_path
        self.enabled = enabled
        self._processed_urls: set[str] = set()

    def load(self) -> None:
        """
        从磁盘加载已处理链接。
        """
        ensure_project_dirs()

        if not self.enabled:
            self._processed_urls = set()
            return

        if not self.db_path.exists():
            self._processed_urls = set()
            return

        try:
            raw = self.db_path.read_text(encoding="utf-8")
            data = json.loads(raw)

            if isinstance(data, list):
                self._processed_urls = {str(item) for item in data}
            else:
                logging.warning("processed_urls.json 格式异常，已重置为空集合")
                self._processed_urls = set()

        except Exception:
            logging.exception("加载 processed_urls.json 失败，已重置为空集合")
            self._processed_urls = set()

    def save(self) -> None:
        """
        将已处理链接写回磁盘。
        """
        ensure_project_dirs()

        if not self.enabled:
            return

        try:
            self.db_path.write_text(
                json.dumps(
                    sorted(self._processed_urls),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception:
            logging.exception("保存 processed_urls.json 失败")

    def contains(self, url: str) -> bool:
        """
        判断某链接是否已经处理过。
        """
        return url in self._processed_urls

    def add(self, url: str) -> None:
        """
        添加已处理链接，并在启用持久化时立即保存。
        """
        self._processed_urls.add(url)
        if self.enabled:
            self.save()

    def remove(self, url: str) -> None:
        """
        从已处理集合中移除链接。
        一般很少用，保留给后续调试或回滚场景。
        """
        if url in self._processed_urls:
            self._processed_urls.remove(url)
            if self.enabled:
                self.save()

    def size(self) -> int:
        """
        返回当前已记录链接数量。
        """
        return len(self._processed_urls)

    def all_urls(self) -> set[str]:
        """
        返回当前所有已处理链接的拷贝。
        """
        return set(self._processed_urls)


__all__ = [
    "DedupStore",
]