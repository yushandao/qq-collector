import asyncio
import logging

from app import App
from config import (
    GROUP_ID_NAME_MAP,
    HEADLESS,
    LISTEN_GROUP_IDS,
    RUN_MODE,
    USER_NAME,
    USER_STUDENT_ID,
    USE_PERSISTENT_BROWSER_PROFILE,
    validate_config,
)
from logger import setup_logger


def log_startup_summary() -> None:
    """
    启动时打印一份简要配置摘要，便于确认当前运行参数。
    """
    logging.info("========== 启动配置摘要 ==========")
    logging.info("RUN_MODE=%s", RUN_MODE)
    logging.info("HEADLESS=%s", HEADLESS)
    logging.info("USE_PERSISTENT_BROWSER_PROFILE=%s", USE_PERSISTENT_BROWSER_PROFILE)
    logging.info("USER_NAME=%s", USER_NAME)
    logging.info("USER_STUDENT_ID=%s", USER_STUDENT_ID)

    if LISTEN_GROUP_IDS:
        logging.info("当前仅监听指定群：%s", sorted(LISTEN_GROUP_IDS))
        if GROUP_ID_NAME_MAP:
            visible_map = {
                gid: GROUP_ID_NAME_MAP[gid]
                for gid in sorted(LISTEN_GROUP_IDS)
                if gid in GROUP_ID_NAME_MAP
            }
            if visible_map:
                logging.info("群备注映射：%s", visible_map)
    else:
        logging.info("当前监听所有群（适合测试阶段）")

    logging.info("==================================")


async def async_main() -> None:
    """
    异步主入口。
    """
    validate_config()
    app = App()
    await app.run()


def main() -> None:
    """
    同步主入口。
    """
    setup_logger()
    log_startup_summary()

    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        logging.info("收到 Ctrl+C，程序退出")
    except Exception:
        logging.exception("程序发生未处理异常")
        raise


if __name__ == "__main__":
    main()