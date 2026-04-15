import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional

from playwright.async_api import (
    Browser,
    BrowserContext,
    Locator,
    Page,
    Playwright,
    async_playwright,
)

from config import (
    COMMON_CONFIRM_TEXTS,
    COMMON_POPUP_TEXTS,
    FORM_CLOSED_TEXTS,
    FORM_SUCCESS_TEXTS,
    HEADLESS,
    LOGIN_HINT_TEXTS,
    NAME_FIELD_KEYWORDS,
    PAGE_SETTLE_MS,
    PAGE_TIMEOUT_MS,
    PROFILE_DIR,
    RUN_MODE,
    SCREENSHOT_DIR,
    STUDENT_ID_FIELD_KEYWORDS,
    USE_PERSISTENT_BROWSER_PROFILE,
    USER_NAME,
    USER_STUDENT_ID,
    ensure_project_dirs,
)
from models import FormHandleResult, FormTask


PageStatus = Literal["ok", "closed", "already_submitted", "login_required"]

INTERACTIVE_SELECTOR = (
    "input:not([type='hidden']):not([disabled]), "
    "textarea:not([disabled]), "
    "[contenteditable='true']:not([disabled]), "
    "[role='textbox']"
)


class FormHandler:
    """
    腾讯文档收集表处理器。

    最新字段定位策略：
    - 先找“姓名 / 学号”标题文本
    - 再从标题文本节点向上找对应题块
    - 最后只在题块内部找输入框

    这样可以避免“姓名题块绑定到学号输入框”的串题问题。
    """

    def __init__(self) -> None:
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None

    async def start(self) -> None:
        ensure_project_dirs()

        if self.playwright is not None:
            return

        self.playwright = await async_playwright().start()

        if USE_PERSISTENT_BROWSER_PROFILE:
            self.context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                headless=HEADLESS,
                viewport={"width": 1440, "height": 960},
                args=["--start-maximized"],
            )
        else:
            self.browser = await self.playwright.chromium.launch(
                headless=HEADLESS,
                args=["--start-maximized"],
            )
            self.context = await self.browser.new_context(
                viewport={"width": 1440, "height": 960}
            )

        self.context.set_default_timeout(PAGE_TIMEOUT_MS)
        logging.info("Playwright 浏览器初始化完成")

    async def close(self) -> None:
        try:
            if self.context is not None:
                await self.context.close()
        except Exception:
            logging.exception("关闭浏览器上下文失败")
        finally:
            self.context = None

        try:
            if self.browser is not None:
                await self.browser.close()
        except Exception:
            logging.exception("关闭浏览器实例失败")
        finally:
            self.browser = None

        try:
            if self.playwright is not None:
                await self.playwright.stop()
        except Exception:
            logging.exception("关闭 Playwright 失败")
        finally:
            self.playwright = None

    async def handle_task(self, task: FormTask) -> FormHandleResult:
        if self.context is None:
            raise RuntimeError("FormHandler 尚未启动，请先调用 start()")

        page = await self.context.new_page()
        page.set_default_timeout(PAGE_TIMEOUT_MS)

        try:
            logging.info("打开表单页面：%s", task.url)
            await page.goto(task.url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
            await page.wait_for_timeout(PAGE_SETTLE_MS)
            await self._dismiss_common_popups(page)

            status = await self._detect_page_status(page)

            if status == "closed":
                screenshot = await self._take_screenshot(page, "closed_form", task.url)
                return FormHandleResult(
                    success=True,
                    status="closed",
                    detail="表单已关闭、已满或已结束",
                    screenshot_path=screenshot,
                )

            if status == "already_submitted":
                screenshot = await self._take_screenshot(page, "already_submitted", task.url)
                return FormHandleResult(
                    success=True,
                    status="already_submitted",
                    detail="当前页面显示该表单已提交",
                    screenshot_path=screenshot,
                )

            if status == "login_required":
                screenshot = await self._take_screenshot(page, "login_required", task.url)
                return FormHandleResult(
                    success=False,
                    status="login_required",
                    detail="检测到需要先登录腾讯文档",
                    screenshot_path=screenshot,
                )

            if RUN_MODE == "open_only":
                screenshot = await self._take_screenshot(page, "open_only", task.url)
                return FormHandleResult(
                    success=True,
                    status="success",
                    detail="已打开表单（open_only 模式）",
                    screenshot_path=screenshot,
                )

            fill_ok = await self._fill_required_fields(page)
            if not fill_ok:
                screenshot = await self._take_screenshot(page, "fill_failed", task.url)
                return FormHandleResult(
                    success=False,
                    status="fill_failed",
                    detail="未能完整识别并填写姓名/学号字段",
                    screenshot_path=screenshot,
                )

            filled_screenshot = await self._take_screenshot(page, "filled", task.url)

            if RUN_MODE == "fill_only":
                return FormHandleResult(
                    success=True,
                    status="success",
                    detail="已完成自动填写（fill_only 模式）",
                    screenshot_path=filled_screenshot,
                )

            if RUN_MODE == "fill_and_submit":
                submit_ok = await self._submit_form(page)
                submit_screenshot = await self._take_screenshot(page, "after_submit", task.url)

                if submit_ok:
                    return FormHandleResult(
                        success=True,
                        status="success",
                        detail="已完成自动填写并提交",
                        screenshot_path=submit_screenshot,
                    )

                return FormHandleResult(
                    success=False,
                    status="submit_failed",
                    detail="已填写，但提交失败或未检测到成功状态",
                    screenshot_path=submit_screenshot,
                )

            screenshot = await self._take_screenshot(page, "unknown_run_mode", task.url)
            return FormHandleResult(
                success=False,
                status="error",
                detail=f"未知 RUN_MODE: {RUN_MODE}",
                screenshot_path=screenshot,
            )

        except Exception as exc:
            logging.exception("处理表单任务时发生异常：%s", task.url)
            screenshot = await self._safe_screenshot_on_error(page, task.url)
            return FormHandleResult(
                success=False,
                status="error",
                detail=f"异常: {exc}",
                screenshot_path=screenshot,
            )
        finally:
            await page.close()

    async def _detect_page_status(self, page: Page) -> PageStatus:
        for text in FORM_CLOSED_TEXTS:
            if await self._has_visible_text(page, text):
                return "closed"

        for text in FORM_SUCCESS_TEXTS:
            if await self._has_visible_text(page, text):
                return "already_submitted"

        page_url = page.url.lower()
        if "login" in page_url:
            return "login_required"

        if "docs.qq.com" in page_url:
            for text in LOGIN_HINT_TEXTS:
                if await self._has_visible_text(page, text):
                    return "login_required"

        return "ok"

    async def _fill_required_fields(self, page: Page) -> bool:
        """
        先按标题找题块，再在题块内部找输入框。
        同时强制保证：姓名框和学号框不能是同一个输入框。
        """
        name_target = await self._find_field_target_by_keywords(
            page,
            list(NAME_FIELD_KEYWORDS),
            field_name="姓名",
        )
        if name_target is None:
            logging.error("未找到姓名字段对应题块")
            return False

        student_id_target = await self._find_field_target_by_keywords(
            page,
            list(STUDENT_ID_FIELD_KEYWORDS),
            field_name="学号",
        )
        if student_id_target is None:
            logging.error("未找到学号字段对应题块")
            return False

        if await self._is_same_input(name_target, student_id_target):
            logging.error("姓名字段和学号字段定位到了同一个输入框，停止填写")
            return False

        await self._fill_target(name_target, USER_NAME)
        logging.info("已填写字段：姓名")

        await self._dismiss_input_overlay(page)

        await self._fill_target(student_id_target, USER_STUDENT_ID)
        logging.info("已填写字段：学号")

        await self._dismiss_input_overlay(page)

        return True

    async def _dismiss_input_overlay(self, page: Page) -> None:
        """
        关闭输入后的候选层/自动补全层，避免阻挡下一个输入框。
        """
        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(50)
        except Exception:
            pass

        try:
            await page.locator("body").click(position={"x": 5, "y": 5}, timeout=1000)
            await page.wait_for_timeout(50)
        except Exception:
            pass

    async def _find_field_target_by_keywords(
            self,
            page: Page,
            keywords: list[str],
            field_name: str,
    ) -> Optional[Locator]:
        for keyword in keywords:
            target = await self._find_field_target_by_keyword(page, keyword, field_name)
            if target is not None:
                return target
        return None

    async def _find_field_target_by_keyword(
            self,
            page: Page,
            keyword: str,
            field_name: str,
    ) -> Optional[Locator]:
        """
        从最小标题节点出发，向上找题块，再在题块内找输入框。
        """
        label_nodes = await self._find_label_nodes(page, keyword)

        for idx, label_node in enumerate(label_nodes, start=1):
            label_text = await self._safe_inner_text(label_node)
            if not label_text:
                continue

            logging.info(
                "字段[%s] 匹配关键词[%s]，候选标题节点 #%s：%s",
                field_name,
                keyword,
                idx,
                self._short_text(label_text),
            )

            block = await self._find_question_block_from_label_node(label_node)
            if block is None:
                continue

            block_text = await self._extract_block_text(block)
            if not block_text:
                continue

            logging.info(
                "字段[%s] 题块文本：%s",
                field_name,
                self._short_text(block_text),
            )

            target = await self._find_input_in_block(block)
            if target is not None:
                logging.info(
                    "字段[%s] 已锁定题块：%s",
                    field_name,
                    self._short_text(block_text),
                )
                return target

        return None

    async def _find_label_nodes(self, page: Page, keyword: str) -> list[Locator]:
        """
        只找“最小标题节点”：
        - 自身文本包含 keyword
        - 子孙节点里不再包含 keyword
        - 节点可见
        - 文本长度不能太长
        - 节点自身不能是输入控件
        """
        locator = page.locator(
            f"xpath=//*[contains(normalize-space(string(.)), '{keyword}') "
            f"and not(.//*[contains(normalize-space(string(.)), '{keyword}')])]"
        )

        candidates: list[Locator] = []
        count = min(await locator.count(), 50)

        for index in range(count):
            node = locator.nth(index)

            try:
                if not await node.is_visible():
                    continue
            except Exception:
                continue

            text = await self._safe_inner_text(node)
            if not text:
                continue

            normalized = self._normalize_text(text)

            if keyword not in normalized:
                continue

            # 标题节点不能太长，避免整页大容器误入
            if len(normalized) > 20:
                continue

            if await self._is_interactive_node(node):
                continue

            candidates.append(node)

        return candidates

    async def _find_question_block_from_label_node(self, label_node: Locator) -> Optional[Locator]:
        """
        从标题节点向上找题块。

        优先题块要求：
        - 只包含 1 个输入控件
        - 有文本
        - 容器尽量小
        """
        strict_xpath = (
            "xpath=ancestor::*["
            "("
            "count(.//input[not(@type='hidden') and not(@disabled)]) + "
            "count(.//textarea[not(@disabled)]) + "
            "count(.//*[@contenteditable='true' and not(@disabled)]) + "
            "count(.//*[@role='textbox'])"
            ") = 1 "
            "and normalize-space(string(.)) != ''"
            "][1]"
        )
        strict_block = label_node.locator(strict_xpath)
        item = await self._first_visible(strict_block)
        if item is not None:
            return item

        fallback_xpath = (
            "xpath=ancestor::*["
            "("
            "count(.//input[not(@type='hidden') and not(@disabled)]) + "
            "count(.//textarea[not(@disabled)]) + "
            "count(.//*[@contenteditable='true' and not(@disabled)]) + "
            "count(.//*[@role='textbox'])"
            ") <= 2 "
            "and normalize-space(string(.)) != ''"
            "][1]"
        )
        fallback_block = label_node.locator(fallback_xpath)
        return await self._first_visible(fallback_block)

    async def _find_input_in_block(self, block: Locator) -> Optional[Locator]:
        inputs = block.locator(INTERACTIVE_SELECTOR)
        return await self._first_visible_enabled(inputs)

    async def _is_same_input(self, a: Locator, b: Locator) -> bool:
        """
        判断两个 Locator 是否指向同一个输入元素。
        """
        try:
            box_a = await a.bounding_box()
            box_b = await b.bounding_box()
        except Exception:
            return False

        if not box_a or not box_b:
            return False

        return (
                abs(box_a["x"] - box_b["x"]) < 1
                and abs(box_a["y"] - box_b["y"]) < 1
                and abs(box_a["width"] - box_b["width"]) < 1
                and abs(box_a["height"] - box_b["height"]) < 1
        )

    async def _extract_block_text(self, block: Locator) -> str:
        """
        提取题块文本，移除输入框和按钮，尽量只保留标题/说明。
        """
        try:
            text = await block.evaluate(
                """el => {
                    const cloned = el.cloneNode(true);
                    cloned.querySelectorAll(
                        'input, textarea, button, [role="button"], [contenteditable="true"], [role="textbox"]'
                    ).forEach(node => node.remove());
                    return (cloned.innerText || cloned.textContent || '')
                        .replace(/\\s+/g, ' ')
                        .trim();
                }"""
            )
        except Exception:
            return ""

        if not isinstance(text, str):
            return ""

        return self._normalize_text(text)

    async def _find_input_in_block(self, block: Locator) -> Optional[Locator]:
        inputs = block.locator(INTERACTIVE_SELECTOR)
        return await self._first_visible_enabled(inputs)

    async def _submit_form(self, page: Page) -> bool:
        submit_button = await self._find_submit_button(page)
        if submit_button is None:
            logging.error("未找到提交按钮")
            return False

        await submit_button.click()
        await page.wait_for_timeout(1200)

        confirm_button = await self._find_confirm_button(page)
        if confirm_button is not None:
            try:
                await confirm_button.click()
                await page.wait_for_timeout(1200)
            except Exception:
                logging.debug("二次确认按钮点击失败，继续判断结果")

        for text in FORM_SUCCESS_TEXTS:
            if await self._has_visible_text(page, text):
                return True

        submit_button_after = await self._find_submit_button(page)
        if submit_button_after is None:
            return True

        return False

    async def _dismiss_common_popups(self, page: Page) -> None:
        for text in COMMON_POPUP_TEXTS:
            locator = page.get_by_text(text, exact=False)
            item = await self._first_visible(locator)
            if item is not None:
                try:
                    await item.click(timeout=1000)
                    await page.wait_for_timeout(250)
                except Exception:
                    continue

    async def _find_submit_button(self, page: Page) -> Optional[Locator]:
        candidates = [
            page.get_by_role("button", name=re.compile(r"提交")),
            page.get_by_text("提交", exact=False),
            page.locator(
                "xpath=//*[self::button or @role='button' or contains(@class,'button')]"
                "[contains(normalize-space(string(.)),'提交')]"
            ),
        ]

        for locator in candidates:
            item = await self._first_visible_enabled(locator)
            if item is not None:
                return item

        return None

    async def _find_confirm_button(self, page: Page) -> Optional[Locator]:
        candidates: list[Locator] = []

        for text in COMMON_CONFIRM_TEXTS:
            candidates.append(page.get_by_role("button", name=re.compile(text)))
            candidates.append(page.get_by_text(text, exact=False))

        for locator in candidates:
            item = await self._first_visible_enabled(locator)
            if item is not None:
                return item

        return None

    async def _fill_target(self, target: Locator, value: str) -> None:
        """
        强制覆盖式填写。
        """
        try:
            await target.click()
        except Exception:
            pass

        try:
            await target.fill("")
        except Exception:
            pass

        try:
            await target.click()
            await target.press("Control+A")
            await target.press("Backspace")
        except Exception:
            pass

        try:
            await target.fill(value)
            return
        except Exception:
            pass

        try:
            await target.click()
            await target.press("Control+A")
            await target.press("Backspace")
            await target.type(value, delay=40)
            return
        except Exception:
            pass

        await target.evaluate(
            """(el, val) => {
                if ('value' in el) {
                    el.value = '';
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.value = val;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                } else {
                    el.textContent = '';
                    el.textContent = val;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                }
            }""",
            value,
        )

    async def _has_visible_text(self, page: Page, text: str) -> bool:
        locator = page.get_by_text(text, exact=False)
        item = await self._first_visible(locator)
        return item is not None

    async def _is_interactive_node(self, node: Locator) -> bool:
        try:
            tag_name = await node.evaluate("el => (el.tagName || '').toLowerCase()")
            if tag_name in {"input", "textarea", "button"}:
                return True

            role = await node.get_attribute("role")
            if role in {"textbox", "button"}:
                return True

            contenteditable = await node.get_attribute("contenteditable")
            if contenteditable == "true":
                return True
        except Exception:
            return False

        return False

    async def _safe_inner_text(self, node: Locator) -> str:
        try:
            text = await node.inner_text()
        except Exception:
            try:
                text = await node.text_content()
            except Exception:
                return ""

        if not isinstance(text, str):
            return ""

        return self._normalize_text(text)

    @staticmethod
    def _normalize_text(text: str) -> str:
        return re.sub(r"\s+", " ", text or "").strip()

    @staticmethod
    def _short_text(text: str, max_len: int = 80) -> str:
        if len(text) <= max_len:
            return text
        return text[:max_len] + "..."

    async def _first_visible(self, locator: Locator) -> Optional[Locator]:
        try:
            count = min(await locator.count(), 20)
        except Exception:
            return None

        for index in range(count):
            item = locator.nth(index)
            try:
                if await item.is_visible():
                    return item
            except Exception:
                continue

        return None

    async def _first_visible_enabled(self, locator: Locator) -> Optional[Locator]:
        try:
            count = min(await locator.count(), 20)
        except Exception:
            return None

        for index in range(count):
            item = locator.nth(index)
            try:
                if await item.is_visible() and await item.is_enabled():
                    return item
            except Exception:
                continue

        return None

    async def _take_screenshot(self, page: Page, prefix: str, url: str) -> Path:
        path = self._build_screenshot_path(prefix, url)
        await page.screenshot(path=str(path), full_page=True)
        return path

    async def _safe_screenshot_on_error(self, page: Page, url: str) -> Optional[Path]:
        try:
            return await self._take_screenshot(page, "error", url)
        except Exception:
            return None

    def _build_screenshot_path(self, prefix: str, url: str) -> Path:
        ensure_project_dirs()

        tail = url.rstrip("/").split("/")[-1] if url else "unknown"
        safe_tail = re.sub(r"[^A-Za-z0-9_-]+", "_", tail)[:40]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{safe_tail}_{timestamp}.png"
        return SCREENSHOT_DIR / filename


__all__ = [
    "FormHandler",
]