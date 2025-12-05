from typing import Any
from pydantic import BaseModel, Field


class ArticleModel(BaseModel):
    product_url: str = Field(..., alias="Ссылка на товар")
    vendor_code: int = Field(..., alias="Артикул")
    name: str = Field(..., alias="Название")
    price: float | None = Field(None, alias="Цена")
    description: str = Field(..., alias="Описание")
    image_urls: str = Field(..., alias="Ссылки на изображения")
    characteristics: list[dict[str, Any]] = Field(..., alias="Характеристики")
    grouped_characteristics: list[dict[str, Any]] = Field(..., alias="Группированные характеристики")
    seller_name: str = Field(..., alias="Название селлера")
    seller_url: str = Field(..., alias="Ссылка на селлера")
    sizes: str = Field(..., alias="Размеры товара")
    stock_quantity: int | None = Field(None, alias="Остатки по товару")
    rating: int | None = Field(None, alias="Рейтинг")
    feedbacks_count: int | None = Field(None, alias="Количество отзывов")

    model_config = {"populate_by_name": True}

