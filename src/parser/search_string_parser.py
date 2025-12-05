import asyncio
import logging
from typing import Any
from urllib.parse import urlencode
from curl_cffi.requests import AsyncSession
from src.settings.config import DEFAULT_HEADERS, DEFAULT_PARAMS

logger = logging.getLogger(__name__)


class WildberriesSearchStringParser:
    """Асинхронный парсер для API Wildberries с использованием curl_cffi"""

    BASE_URL = (
        "https://www.wildberries.ru/__internal/u-search/exactmatch/ru/common/v18/search"
    )

    def __init__(
        self,
        max_concurrent: int = 10,
        cookies: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        **default_params,
    ):
        self.default_params = {**DEFAULT_PARAMS, **default_params}
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.cookies = cookies or {}
        self.cookies.update({"_cp": "1"})
        self.custom_headers = headers
        self.session: AsyncSession | None = None

    def _get_base_headers(self) -> dict[str, str]:
        if self.custom_headers:
            return self.custom_headers.copy()

        return DEFAULT_HEADERS.copy()

    def _safe_encode_header(self, value: str) -> str:
        try:
            value.encode("latin-1")
            return value
        except UnicodeEncodeError:
            return value.encode("latin-1", "replace").decode("latin-1")

    def _prepare_headers(self, headers: dict[str, str]) -> dict[str, str]:
        return {
            key: self._safe_encode_header(str(value)) for key, value in headers.items()
        }

    async def _get_session(self) -> AsyncSession:
        if self.session is None:
            self.session = AsyncSession(
                cookies=self.cookies,
                impersonate="chrome110",
                timeout=30,
            )

        return self.session

    async def search(self, query: str, page: int = 1, **kwargs) -> dict[str, Any]:
        """
        Выполняет асинхронный поиск по запросу

        Args:
            query: Поисковый запрос
            page: Номер страницы (по умолчанию 1)
            **kwargs: Дополнительные параметры для переопределения дефолтных
                Можно передавать фильтры: f14177451=15000203 (страна производителя "Россия")
                и другие фильтры формата f{ID}={value}

        Returns:
            Словарь с результатами поиска
        """
        async with self.semaphore:
            params = {**self.default_params, **kwargs}
            params["query"] = query
            params["page"] = page

            url = f"{self.BASE_URL}?{urlencode(params, doseq=True)}"

            referer_params = {}
            if "query" in params:
                referer_params["search"] = params["query"]
            if "page" in params:
                referer_params["page"] = params["page"]
            if "sort" in params:
                referer_params["sort"] = params["sort"]

            for k, v in params.items():
                if k.startswith("f"):
                    referer_params[k] = v

            search_params = urlencode(referer_params, doseq=True)
            referer = (
                f"https://www.wildberries.ru/catalog/0/search.aspx?{search_params}"
            )

            session = await self._get_session()

            request_headers = self._get_base_headers().copy()
            request_headers["referer"] = referer

            request_headers = self._prepare_headers(request_headers)

            try:
                response = await session.get(
                    url,
                    headers=request_headers,
                )

                if response.status_code == 498:
                    raise Exception(
                        "Ошибка 498: Запрос заблокирован. "
                        "Проверьте cookies и заголовки."
                    )

                response.raise_for_status()
                data = response.json()

                logger.info(
                    "Search status=%s total=%s",
                    response.status_code,
                    data.get("total", "нет"),
                )

                return data

            except Exception as e:
                if "498" in str(e):
                    raise
                if hasattr(e, "status_code") and e.status_code == 498:
                    raise Exception(
                        "Ошибка 498: Запрос заблокирован сервером. "
                        "Возможно, cookies устарели или неверны."
                    )
                raise Exception(f"Ошибка при запросе к API: {e}")

    async def get_total(self, query: str, page: int = 1, **kwargs) -> int:
        """
        Получает общее количество товаров по запросу

        Args:
            query: Поисковый запрос
            page: Номер страницы
            **kwargs: Дополнительные параметры

        Returns:
            Общее количество товаров (total)
        """
        data = await self.search(query, page, **kwargs)
        return data.get("total", 0)

    async def get_products(
        self, query: str, page: int = 1, **kwargs
    ) -> list[dict[str, Any]]:
        """
        Получает список товаров по запросу

        Args:
            query: Поисковый запрос
            page: Номер страницы
            **kwargs: Дополнительные параметры

        Returns:
            Список товаров
        """
        data = await self.search(query, page, **kwargs)
        return data.get("products", [])

    async def get_all_pages(
        self, query: str, max_pages: int | None = None, **kwargs
    ) -> list[dict[str, Any]]:
        first_page_data = await self.search(query, page=1, **kwargs)
        total = first_page_data.get("total", 0)

        first_page_products = []
        if "products" in first_page_data:
            products = first_page_data.get("products", [])
            if isinstance(products, list):
                first_page_products = products
        elif "data" in first_page_data and "products" in first_page_data["data"]:
            first_page_products = first_page_data["data"]["products"]

        products_per_page = len(first_page_products)

        if total == 0 or products_per_page == 0:
            return []

        total_pages = (total + products_per_page - 1) // products_per_page

        if max_pages:
            total_pages = min(total_pages, max_pages)

        tasks = [
            self.search(query, page=page, **kwargs)
            for page in range(1, total_pages + 1)
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_products = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("Ошибка при получении страницы: %s", result)
                continue
            if isinstance(result, dict):
                products = []
                if "products" in result:
                    products_list = result.get("products", [])
                    if isinstance(products_list, list):
                        products = products_list
                elif "data" in result and "products" in result["data"]:
                    products = result["data"]["products"]
                all_products.extend(products)

        return all_products

    async def close(self):
        """Закрывает сессию"""
        if self.session:
            await self.session.close()
            self.session = None
