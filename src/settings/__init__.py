from .saver import save_articles_to_xlsx
from .schemas import ArticleModel
from .config import DEFAULT_HEADERS, DEFAULT_PARAMS

__all__ = [
    "save_articles_to_xlsx",
    "ArticleModel",
    "DEFAULT_HEADERS",
    "DEFAULT_PARAMS",
    "safe_encode_header",
    "prepare_headers",
]


def safe_encode_header(value: str) -> str:
    try:
        value.encode("latin-1")
        return value
    except UnicodeEncodeError:
        return value.encode("latin-1", "replace").decode("latin-1")


def prepare_headers(headers: dict[str, str]) -> dict[str, str]:
    return {key: safe_encode_header(str(value)) for key, value in headers.items()}


async def get_sku_url_data(sku):
    part = sku[:-3]
    vol = int(part[:-2])
    if 0 <= vol <= 143:
        basket = "01"
    elif 144 <= vol <= 287:
        basket = "02"
    elif 288 <= vol <= 431:
        basket = "03"
    elif 432 <= vol <= 719:
        basket = "04"
    elif 720 <= vol <= 1007:
        basket = "05"
    elif 1008 <= vol <= 1061:
        basket = "06"
    elif 1062 <= vol <= 1115:
        basket = "07"
    elif 1116 <= vol <= 1169:
        basket = "08"
    elif 1170 <= vol <= 1313:
        basket = "09"
    elif 1314 <= vol <= 1601:
        basket = "10"
    elif 1602 <= vol <= 1655:
        basket = "11"
    elif 1656 <= vol <= 1919:
        basket = "12"
    elif 1920 <= vol <= 2045:
        basket = "13"
    elif 2046 <= vol <= 2189:
        basket = "14"
    elif 2190 <= vol <= 2405:
        basket = "15"
    elif 2406 <= vol <= 2621:
        basket = "16"
    elif 2622 <= vol <= 2837:
        basket = "17"
    elif 2838 <= vol <= 3053:
        basket = "18"
    elif 3054 <= vol <= 3269:
        basket = "19"
    elif 3270 <= vol <= 3485:
        basket = "20"
    elif 3486 <= vol <= 3701:
        basket = "21"
    elif 3702 <= vol <= 3917:
        basket = "22"
    elif 3918 <= vol <= 4133:
        basket = "23"
    elif 4134 <= vol <= 4349:
        basket = "24"
    elif 4350 <= vol <= 4565:
        basket = "25"
    elif 4566 <= vol <= 4877:
        basket = "26"
    elif 4878 <= vol <= 5189:
        basket = "27"
    elif 5190 <= vol <= 5501:
        basket = "28"
    elif 5502 <= vol <= 5813:
        basket = "29"
    elif 5814 <= vol <= 6125:
        basket = "30"
    elif 6126 <= vol <= 6437:
        basket = "31"
    elif 6438 <= vol <= 6749:
        basket = "32"
    elif 6750 <= vol <= 7061:
        basket = "33"
    elif 7062 <= vol <= 7373:
        basket = "34"
    elif 7374 <= vol <= 7685:
        basket = "35"
    elif 7686 <= vol <= 7997:
        basket = "36"
    elif 7998 <= vol <= 8309:
        basket = "37"
    else:
        basket = "38"
    return basket, str(vol), part
