import asyncio
import json
import logging
from typing import Any, Awaitable, Callable, Optional

import websockets
from websockets import ConnectionClosed

from config import WS_RECONNECT_DELAY, WS_TOKEN, WS_URL


EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class NapCatWSClient:
    """
    NapCat / OneBot v11 正向 WebSocket 客户端。

    职责：
    - 连接 NapCat WebSocket 服务端
    - 自动断线重连
    - 接收 JSON 消息
    - 初步过滤非 message / 非 group 事件
    - 将群消息事件交给上层回调处理

    不负责：
    - 业务解析
    - 链接提取
    - 去重
    - 表单自动化
    """

    def __init__(
        self,
        ws_url: str = WS_URL,
        ws_token: str = WS_TOKEN,
        reconnect_delay: int = WS_RECONNECT_DELAY,
        on_group_message: Optional[EventHandler] = None,
    ) -> None:
        self.ws_url = ws_url
        self.ws_token = ws_token
        self.reconnect_delay = reconnect_delay
        self.on_group_message = on_group_message

    async def run_forever(self) -> None:
        """
        持续运行 WebSocket 会话。
        若连接中断，则等待指定时间后自动重连。
        """
        while True:
            try:
                await self._run_session()
            except asyncio.CancelledError:
                raise
            except Exception:
                logging.exception(
                    "WebSocket 会话异常，将在 %s 秒后重连",
                    self.reconnect_delay,
                )
                await asyncio.sleep(self.reconnect_delay)

    async def _run_session(self) -> None:
        """
        单次 WebSocket 会话。
        """
        connect_kwargs: dict[str, Any] = {
            "ping_interval": 20,
            "ping_timeout": 20,
            "max_size": 10 * 1024 * 1024,
        }

        if self.ws_token:
            connect_kwargs["additional_headers"] = {
                "Authorization": f"Bearer {self.ws_token}"
            }

        try:
            async with websockets.connect(self.ws_url, **connect_kwargs) as ws:
                logging.info("已连接 NapCat WebSocket：%s", self.ws_url)
                await self._consume_messages(ws)
        except TypeError:
            # 兼容旧版 websockets：使用 extra_headers
            connect_kwargs.pop("additional_headers", None)
            if self.ws_token:
                connect_kwargs["extra_headers"] = {
                    "Authorization": f"Bearer {self.ws_token}"
                }

            async with websockets.connect(self.ws_url, **connect_kwargs) as ws:
                logging.info("已连接 NapCat WebSocket：%s", self.ws_url)
                await self._consume_messages(ws)

    async def _consume_messages(self, ws: Any) -> None:
        """
        持续消费 WebSocket 消息。
        """
        try:
            async for raw in ws:
                event = self._parse_json(raw)
                if event is None:
                    continue

                if not self._is_group_message_event(event):
                    continue

                if self.on_group_message is not None:
                    await self.on_group_message(event)

        except asyncio.CancelledError:
            raise
        except ConnectionClosed:
            logging.warning("WebSocket 连接已关闭")
            raise
        except Exception:
            logging.exception("消费 WebSocket 消息时发生异常")
            raise

    @staticmethod
    def _parse_json(raw: str) -> Optional[dict[str, Any]]:
        """
        将原始字符串解析为 JSON 对象。
        解析失败则返回 None。
        """
        try:
            data = json.loads(raw)
        except Exception:
            logging.warning("收到非 JSON 消息，已忽略")
            return None

        if not isinstance(data, dict):
            logging.warning("收到非对象类型 JSON，已忽略")
            return None

        return data

    @staticmethod
    def _is_group_message_event(event: dict[str, Any]) -> bool:
        """
        只保留群聊消息事件。
        """
        post_type = event.get("post_type")
        message_type = event.get("message_type")

        if message_type != "group":
            return False

        return post_type in {"message", "message_sent"}


__all__ = [
    "EventHandler",
    "NapCatWSClient",
]