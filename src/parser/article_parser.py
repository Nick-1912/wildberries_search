import asyncio
import logging
from typing import Any
from curl_cffi.requests import AsyncSession
from src.settings import (
    get_sku_url_data,
    DEFAULT_HEADERS,
    prepare_headers,
)
from src.settings.schemas import ArticleModel

logger = logging.getLogger(__name__)


class WildberriesArticleParser:
    """Асинхронный парсер карточек товаров Wildberries"""

    def __init__(
        self,
        max_concurrent: int = 10,
        cookies: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ):
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.cookies = cookies or {}
        self.cookies.update({"_cp": "1"})
        self.custom_headers = headers
        self.session: AsyncSession | None = None

    def _get_base_headers(self) -> dict[str, str]:
        if self.custom_headers:
            return self.custom_headers.copy()

        headers = DEFAULT_HEADERS.copy()

        return headers

    async def _get_session(self) -> AsyncSession:
        if self.session is None:
            self.session = AsyncSession(
                cookies=self.cookies,
                impersonate="chrome110",
                timeout=30,
            )

        return self.session

    async def _get_image_urls(self, nm_id: int, photo_count: int) -> list[str]:
        basket, vol, part = await get_sku_url_data(str(nm_id))
        return [
            f"https://basket-{basket}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/images/big/{i}.jpg"
            for i in range(1, photo_count + 1)
        ]

    async def _get_product_details(
        self, nm_ids: list[int]
    ) -> dict[int, dict[str, Any]]:
        if not nm_ids:
            return {}
        params = {
            "appType": 1,
            "curr": "rub",
            "dest": -1257786,
            "spp": 30,
            "hide_vflags": 4294967296,
            "hide_dtype": "9;11",
            "ab_testing": "false",
            "lang": "ru",
            "nm": ";".join(map(str, nm_ids)),
        }

        from urllib.parse import urlencode

        detail_url = (
            f"https://www.wildberries.ru/__internal/u-card/cards/v4/detail?"
            f"{urlencode(params, doseq=True)}"
        )

        session = await self._get_session()
        request_headers = prepare_headers(self._get_base_headers())

        try:
            response = await session.get(detail_url, headers=request_headers)
            response.raise_for_status()
            detail_data = response.json()

            result = {}
            products = detail_data.get("products", [])
            for product in products:
                product_id = product.get("id")
                if product_id:
                    price = None
                    sizes = product.get("sizes", [])
                    if sizes:
                        for size in sizes:
                            price_info = size.get("price", {})
                            if price_info.get("product"):
                                price = price_info.get("product") / 100
                                break

                    total_quantity = 0
                    for size in sizes:
                        stocks = size.get("stocks", [])
                        for stock in stocks:
                            total_quantity += stock.get("qty", 0)

                    result[product_id] = {
                        "price": price,
                        "rating": product.get("rating"),
                        "feedbacks": product.get("feedbacks")
                        or product.get("nmFeedbacks", 0),
                        "totalQuantity": total_quantity
                        or product.get("totalQuantity", 0),
                    }

            return result

        except Exception as e:
            logger.warning("Failed to get product details: %s", e)
            return {}

    async def get_article_data(self, nm_id: int) -> ArticleModel:
        async with self.semaphore:
            basket, vol, part = await get_sku_url_data(str(nm_id))

            card_url = f"https://basket-{basket}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/info/ru/card.json"

            session = await self._get_session()
            request_headers = prepare_headers(self._get_base_headers())

            try:
                response = await session.get(card_url, headers=request_headers)
                response.raise_for_status()
                card_data = response.json()

                result = {
                    "Ссылка на товар": f"https://www.wildberries.ru/catalog/{nm_id}/detail.aspx",
                    "Артикул": card_data.get("nm_id", ""),
                    "Название": card_data.get("imt_name", ""),
                    "Цена": None,
                    "Описание": card_data.get("description", ""),
                    "Ссылки на изображения": "",
                    "Характеристики": card_data.get("options", []),
                    "Группированные характеристики": card_data.get(
                        "grouped_options", []
                    ),
                    "Название селлера": card_data.get("selling", {}).get(
                        "brand_name", ""
                    ),
                    "Ссылка на селлера": (
                        f"https://www.wildberries.ru/brands/{card_data.get('selling', {}).get('brand_hash', '')}"
                        if card_data.get("selling", {}).get("brand_hash")
                        else ""
                    ),
                    "Размеры товара": "",
                    "Остатки по товару": None,
                    "Рейтинг": None,
                    "Количество отзывов": None,
                }

                photo_count = card_data.get("media", {}).get("photo_count", 0)
                if photo_count > 0:
                    image_urls = await self._get_image_urls(nm_id, photo_count)
                    result["Ссылки на изображения"] = ", ".join(image_urls)

                sizes_table = card_data.get("sizes_table", {})
                sizes = []
                if "values" in sizes_table:
                    for size_info in sizes_table["values"]:
                        tech_size = size_info.get("tech_size", "")
                        if tech_size:
                            sizes.append(tech_size)
                result["Размеры товара"] = ", ".join(sizes)

                details = await self._get_product_details([nm_id])
                if nm_id in details:
                    detail_info = details[nm_id]
                    result["Цена"] = detail_info.get("price")
                    result["Рейтинг"] = detail_info.get("rating")
                    result["Количество отзывов"] = detail_info.get("feedbacks", 0)
                    result["Остатки по товару"] = detail_info.get("totalQuantity", 0)

                return ArticleModel(**result)

            except Exception as e:
                raise Exception(
                    f"Ошибка при получении данных карточки товара {nm_id}: {e}"
                )

    async def get_articles_batch(self, nm_ids: list[int]) -> list[ArticleModel]:
        tasks = [self.get_article_data(nm_id) for nm_id in nm_ids]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        articles: list[ArticleModel] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning("Failed to fetch article %s: %s", nm_ids[i], result)
                continue
            if isinstance(result, ArticleModel):
                articles.append(result)

        return articles

    async def close(self):
        """Закрывает сессию"""
        if self.session:
            await self.session.close()
            self.session = None
