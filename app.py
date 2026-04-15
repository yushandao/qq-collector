import asyncio
import logging

from config import (
    FORM_HANDLE_RETRY,
    GROUP_ID_NAME_MAP,
    LISTEN_GROUP_IDS,
    QUEUE_MAXSIZE,
)
from dedup_store import DedupStore
from form_handler import FormHandler
from models import FormHandleResult, FormTask
from parser import parse_event_to_form_links
from ws_client import NapCatWSClient


class App:
    """
    应用总控层。

    职责：
    - 初始化去重存储
    - 初始化浏览器表单处理器
    - 初始化任务队列
    - 接收 NapCat 群消息事件
    - 解析消息中的腾讯表单链接
    - 按群过滤
    - 去重
    - 任务入队
    - 启动 worker 串行处理表单任务
    """

    def __init__(self) -> None:
        self.queue: asyncio.Queue[FormTask] = asyncio.Queue(maxsize=QUEUE_MAXSIZE)
        self.dedup_store = DedupStore()
        self.form_handler = FormHandler()
        self.ws_client = NapCatWSClient(on_group_message=self.handle_group_message)

        # 防止同一链接在“已入队但尚未完成”期间重复入队
        self.inflight_urls: set[str] = set()

        self.worker_task: asyncio.Task | None = None
        self.ws_task: asyncio.Task | None = None

    async def run(self) -> None:
        """
        启动应用。
        """
        self.dedup_store.load()
        await self.form_handler.start()

        self.worker_task = asyncio.create_task(self.worker_loop(), name="form-worker")
        self.ws_task = asyncio.create_task(self.ws_client.run_forever(), name="napcat-ws-client")

        logging.info("应用启动完成，开始监听群消息")

        try:
            await asyncio.gather(self.worker_task, self.ws_task)
        finally:
            await self.shutdown()

    async def shutdown(self) -> None:
        """
        关闭应用资源。
        """
        if self.worker_task is not None:
            self.worker_task.cancel()
            try:
                await self.worker_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logging.exception("关闭 worker_task 时发生异常")

        if self.ws_task is not None:
            self.ws_task.cancel()
            try:
                await self.ws_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logging.exception("关闭 ws_task 时发生异常")

        await self.form_handler.close()
        logging.info("应用已关闭")

    async def handle_group_message(self, event: dict) -> None:
        """
        处理 NapCat 群消息事件。
        """
        group_id = self._safe_int(event.get("group_id"))
        message_id = self._safe_int(event.get("message_id"))
        group_name = self._get_group_display_name(group_id)

        if LISTEN_GROUP_IDS and group_id not in LISTEN_GROUP_IDS:
            return

        text, links = parse_event_to_form_links(event)
        if not links:
            return

        logging.info(
            "捕获到候选群消息 | group_id=%s | group_name=%s | message_id=%s | links=%s",
            group_id,
            group_name,
            message_id,
            links,
        )

        for url in links:
            if self.dedup_store.contains(url):
                logging.info("已处理过，跳过：%s", url)
                continue

            if url in self.inflight_urls:
                logging.info("任务已在处理中，跳过：%s", url)
                continue

            task = FormTask(
                url=url,
                group_id=group_id,
                message_id=message_id,
                raw_text=text,
            )

            try:
                self.inflight_urls.add(url)
                self.queue.put_nowait(task)
                logging.info("任务入队成功：%s", url)
            except asyncio.QueueFull:
                self.inflight_urls.discard(url)
                logging.error("任务队列已满，无法入队：%s", url)

    async def worker_loop(self) -> None:
        """
        串行处理表单任务。
        """
        while True:
            task = await self.queue.get()
            try:
                result = await self.handle_form_task_with_retry(task)
                self.log_form_result(task, result)

                # 只有成功类结果才写入去重状态，避免失败后永久跳过
                if result.success:
                    self.dedup_store.add(task.url)

            finally:
                self.inflight_urls.discard(task.url)
                self.queue.task_done()

    async def handle_form_task_with_retry(self, task: FormTask) -> FormHandleResult:
        """
        带重试的表单处理逻辑。
        """
        last_result: FormHandleResult | None = None

        for attempt in range(1, FORM_HANDLE_RETRY + 1):
            logging.info("开始处理表单 | attempt=%s | url=%s", attempt, task.url)

            result = await self.form_handler.handle_task(task)
            last_result = result

            # 成功、已关闭、已提交过 这些都不需要再重试
            if result.success:
                return result

            if result.status in {"closed", "already_submitted"}:
                return result

            logging.warning(
                "表单处理失败 | attempt=%s | status=%s | detail=%s | url=%s",
                attempt,
                result.status,
                result.detail,
                task.url,
            )

            if attempt < FORM_HANDLE_RETRY:
                await asyncio.sleep(1.5 * attempt)

        return last_result or FormHandleResult(
            success=False,
            status="error",
            detail="未知错误：未获得任何处理结果",
            screenshot_path=None,
        )

    def log_form_result(self, task: FormTask, result: FormHandleResult) -> None:
        """
        统一记录任务处理结果。
        """
        level = logging.INFO if result.success else logging.ERROR
        group_name = self._get_group_display_name(task.group_id)

        logging.log(
            level,
            (
                "表单处理结果 | success=%s | status=%s | group_id=%s | group_name=%s | "
                "message_id=%s | url=%s | detail=%s | screenshot=%s"
            ),
            result.success,
            result.status,
            task.group_id,
            group_name,
            task.message_id,
            task.url,
            result.detail,
            result.screenshot_path,
        )

    @staticmethod
    def _safe_int(value) -> int | None:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _get_group_display_name(group_id: int | None) -> str:
        if group_id is None:
            return "unknown"
        return GROUP_ID_NAME_MAP.get(group_id, "unknown")


__all__ = [
    "App",
]