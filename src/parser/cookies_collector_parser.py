import asyncio
import logging
from typing import Any
from camoufox.async_api import AsyncCamoufox
from playwright.async_api import BrowserContext

logger = logging.getLogger(__name__)


class CookiesCollector:
    def __init__(self, headless: bool = True, humanize: bool | float = False):
        self.headless = headless
        self.humanize = humanize
        self.browser: BrowserContext | None = None
        self.browser_manager: AsyncCamoufox | None = None

    async def _get_browser(self) -> BrowserContext:
        self.browser_manager = AsyncCamoufox(
            headless=self.headless,
            humanize=self.humanize,
        )
        await self.browser_manager.__aenter__()

        browser_or_context = self.browser_manager.browser
        if browser_or_context is None:
            raise Exception("Не удалось создать браузер/контекст")

        if isinstance(browser_or_context, BrowserContext):
            context = browser_or_context
        else:
            context = browser_or_context.contexts[0] if browser_or_context.contexts else await browser_or_context.new_context()

        self.browser = context
        return context

    async def collect_cookies_and_headers(
        self,
        url: str = "https://www.wildberries.ru",
        wait_selector: str | None = None,
    ) -> dict[str, Any]:
        context = await self._get_browser()
        try:
            page = await context.new_page()
            await page.goto(url, wait_until="networkidle")
            await asyncio.sleep(2)

            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=10000)
                except Exception as e:
                    logger.warning("Selector wait failed: %s", e)

            cookies_list = await context.cookies()
            cookies_dict = {cookie["name"]: cookie["value"] for cookie in cookies_list}
            user_agent = await page.evaluate("() => navigator.userAgent")

            await page.goto(
                "https://www.wildberries.ru/catalog/0/search.aspx?search=тест",
                wait_until="networkidle",
            )
            await asyncio.sleep(2)

            headers = {
                "accept": "*/*",
                "accept-language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                "accept-encoding": "gzip, deflate, br",
                "connection": "keep-alive",
                "origin": "https://www.wildberries.ru",
                "referer": "https://www.wildberries.ru/",
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-origin",
                "user-agent": user_agent,
                "x-requested-with": "XMLHttpRequest",
            }

            return {
                "cookies": cookies_dict,
                "headers": headers,
                "user_agent": user_agent,
            }
        finally:
            await self.close()

    async def collect_from_search(
        self, search_query: str = "тест", keep_open: bool = False
    ) -> dict[str, Any]:
        context = await self._get_browser()
        try:
            page = await context.new_page()

            logger.info("Открываем главную страницу Wildberries...")
            await page.goto("https://www.wildberries.ru", wait_until="networkidle")
            await asyncio.sleep(2)

            logger.info("Выполняем поиск: %s", search_query)
            search_url = f"https://www.wildberries.ru/catalog/0/search.aspx?search={search_query}"
            await page.goto(search_url, wait_until="networkidle")
            await asyncio.sleep(2)

            logger.info("Собираем cookies и заголовки...")
            cookies_list = await context.cookies()
            cookies_dict = {cookie["name"]: cookie["value"] for cookie in cookies_list}
            user_agent = await page.evaluate("() => navigator.userAgent")

            headers = {
                "accept": "*/*",
                "accept-language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                "accept-encoding": "gzip, deflate, br",
                "connection": "keep-alive",
                "origin": "https://www.wildberries.ru",
                "referer": search_url,
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-origin",
                "user-agent": user_agent,
                "x-requested-with": "XMLHttpRequest",
            }

            if keep_open:
                logger.info("Браузер останется открытым. Нажмите Enter для закрытия...")
                try:
                    await asyncio.wait_for(asyncio.to_thread(input), timeout=30)
                except asyncio.TimeoutError:
                    pass

            return {
                "cookies": cookies_dict,
                "headers": headers,
                "user_agent": user_agent,
            }
        finally:
            await self.close()

    async def close(self):
        if self.browser:
            await self.browser.close()
            self.browser = None

        if self.browser_manager:
            await self.browser_manager.__aexit__(None, None, None)
            self.browser_manager = None


async def get_cookies_and_headers(
    headless: bool = True,
    keep_open: bool = False,
    humanize: bool | float = False,
) -> dict[str, Any]:
    collector = CookiesCollector(headless=headless, humanize=humanize)
    try:
        return await collector.collect_from_search(keep_open=keep_open)
    finally:
        await collector.close()
