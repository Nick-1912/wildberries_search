from datetime import datetime
from typing import List
import json
import logging
import pandas as pd
from src.settings.schemas import ArticleModel

logger = logging.getLogger(__name__)


def save_articles_to_xlsx(
    articles: List[ArticleModel], filename: str | None = None
) -> str:
    if not articles:
        return ""

    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"wildberries_articles_{timestamp}.xlsx"

    data = []
    for article in articles:
        row = article.model_dump(by_alias=True)
        characteristics = row.get("Характеристики", [])
        characteristics_str = ""
        if characteristics:
            char_list = []
            for char in characteristics:
                if isinstance(char, dict):
                    name = char.get("name", "")
                    value = char.get("value", "")
                    if name and value:
                        char_list.append(f"{name}: {value}")
            characteristics_str = "; ".join(char_list)
            row["Характеристики"] = characteristics_str

        grouped_characteristics = row.get("Группированные характеристики", [])
        grouped_char_str = ""
        if grouped_characteristics:
            grouped_list = []
            for group in grouped_characteristics:
                if isinstance(group, dict):
                    group_name = group.get("group_name", "")
                    options = group.get("options", [])
                    if group_name:
                        group_items = []
                        for opt in options:
                            if isinstance(opt, dict):
                                opt_name = opt.get("name", "")
                                opt_value = opt.get("value", "")
                                if opt_name and opt_value:
                                    group_items.append(f"{opt_name}: {opt_value}")
                        if group_items:
                            grouped_list.append(
                                f"{group_name} ({'; '.join(group_items)})"
                            )
            grouped_char_str = " | ".join(grouped_list)
            row["Группированные характеристики"] = grouped_char_str

        for key, value in list(row.items()):
            if isinstance(value, (list, dict)):
                row[key] = json.dumps(value, ensure_ascii=False)

        data.append(row)

    df = pd.DataFrame(data)
    df.to_excel(filename, index=False, engine="openpyxl")

    logger.info("Saved articles to %s (count=%d)", filename, len(articles))

    return filename
