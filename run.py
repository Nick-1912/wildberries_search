import asyncio
import logging
from typing import Any
from src.parser import (
    WildberriesSearchStringParser,
    WildberriesArticleParser,
    get_cookies_and_headers,
)
from src.settings import save_articles_to_xlsx


def filter_articles_by_rating(
    articles: list[Any], min_rating: float = 4.5
) -> list[Any]:
    """Return only articles with rating >= min_rating."""
    filtered: list[Any] = []
    for article in articles:
        rating = getattr(article, "rating", None)
        try:
            rating_value = float(rating) if rating is not None else None
        except (TypeError, ValueError):
            rating_value = None

        if rating_value is not None and rating_value >= min_rating:
            filtered.append(article)

    return filtered


def setup_logging() -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    return logging.getLogger("run")


async def collect_cookies(logger: logging.Logger) -> dict[str, dict[str, str]] | None:
    logger.info("Collecting cookies and headers via Camoufox")
    try:
        cookies_data = await get_cookies_and_headers(headless=True)
        logger.info("Collected cookies: %d", len(cookies_data["cookies"]))
        return cookies_data
    except Exception as e:
        logger.warning("Failed to collect cookies: %s; continuing without", e)
        return None


async def fetch_products(
    query: str,
    logger: logging.Logger,
    cookies_data: dict[str, dict[str, str]] | None = None,
    *,
    max_pages: int | None = None,
    **search_params: Any,
) -> list[dict[str, Any]]:
    parser = WildberriesSearchStringParser(
        max_concurrent=10,
        cookies=cookies_data["cookies"] if cookies_data else None,
        headers=cookies_data["headers"] if cookies_data else None,
    )
    try:
        total = await parser.get_total(query, **search_params)
        logger.info("Search total reported by API: %d", total)

        products = await parser.get_all_pages(
            query,
            max_pages=max_pages,
            **search_params,
        )
        logger.info(
            "Collected %d products (max_pages=%s, params=%s)",
            len(products),
            max_pages if max_pages is not None else "all",
            search_params if search_params else "none",
        )
        if products:
            first_product = products[0]
            sizes = first_product.get("sizes", [])
            price = None
            if sizes:
                price_info = sizes[0].get("price", {})
                if price_info.get("product"):
                    price = price_info.get("product") / 100

            logger.info(
                "First product id=%s name=%s price=%s",
                first_product.get("id"),
                first_product.get("name", "")[:60],
                price if price is not None else "n/a",
            )
        else:
            logger.info("No products found")
        return products
    finally:
        await parser.close()


async def fetch_and_save_articles(
    products: list[dict[str, Any]],
    cookies_data: dict[str, dict[str, str]] | None,
    query: str,
    logger: logging.Logger,
) -> None:
    article_parser = WildberriesArticleParser(
        max_concurrent=5,
        cookies=cookies_data["cookies"] if cookies_data else None,
        headers=cookies_data["headers"] if cookies_data else None,
    )
    try:
        product_ids: list[int] = [int(p["id"]) for p in products if p.get("id")]
        if not product_ids:
            logger.info("No product IDs for article parsing")
            return

        logger.info("Fetching article cards for %d products", len(product_ids))
        articles = await article_parser.get_articles_batch(product_ids)
        if not articles:
            logger.info("No article cards fetched")
            return

        articles = filter_articles_by_rating(articles, min_rating=4.5)
        logger.info("Articles after rating filter: %d", len(articles))
        if not articles:
            logger.info("No articles passed the rating filter")
            return

        first_article = articles[0]
        logger.info(
            "First card name=%s vendor=%s seller=%s",
            first_article.name[:60],
            first_article.vendor_code,
            first_article.seller_name,
        )
        save_articles_to_xlsx(articles, f"result_{query.replace(' ', '_')}.xlsx")
    finally:
        await article_parser.close()


async def main() -> None:
    logger = setup_logging()

    cookies_data = await collect_cookies(logger)

    query = "пальто из натуральной шерсти"
    # search_params: dict[str, Any] = {}
    search_params: dict[str, Any] = {"f14177451": 15000203, "priceU": "0;1000000"}
    max_pages = None  # None -> fetch all
    logger.info("Search query: %s", query)

    products = await fetch_products(
        query,
        logger,
        cookies_data,
        max_pages=max_pages,
        **search_params,
    )
    if products:
        await fetch_and_save_articles(products, cookies_data, query, logger)


if __name__ == "__main__":
    asyncio.run(main())
