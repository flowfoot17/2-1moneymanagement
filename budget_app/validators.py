"""입력 검증. 통과하면 정리된 값을 돌려주고, 실패하면 AppError를 낸다."""
import re
from datetime import datetime

from budget_app.errors import AppError
from budget_app.models import TransactionType


def validate_date(text: str) -> str:
    value = text.strip()
    error = AppError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15")
    # strptime은 2024-1-5도 허용하므로 자릿수를 먼저 확인한다.
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise error
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise error from None
    return value


def validate_month(text: str) -> str:
    value = text.strip()
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", value) or value.startswith("0000"):
        raise AppError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01")
    return value


def validate_day(text: str) -> int:
    value = text.strip()
    if not re.fullmatch(r"[0-9]{1,2}", value) or not 1 <= int(value) <= 31:
        raise AppError("날짜(일)는 1~31 사이의 정수여야 합니다.", "예: 25")
    return int(value)


def validate_amount(text: str) -> int:
    value = text.strip()
    if not re.fullmatch(r"[0-9]+", value) or int(value) <= 0:
        raise AppError("금액은 1 이상의 정수여야 합니다.", "쉼표 없이 숫자만 입력하세요. 예: 15000")
    return int(value)


def validate_type(text: str) -> TransactionType:
    value = text.strip().lower()
    if value == "income":
        return "income"
    if value == "expense":
        return "expense"
    raise AppError("허용되지 않은 타입입니다.", "income 또는 expense를 입력하세요.")


def validate_category_name(text: str) -> str:
    value = text.strip().lower()
    if not value:
        raise AppError("카테고리명이 비어 있습니다.", "예: food")
    return value


def parse_tags(text: str) -> list[str]:
    """'meal, lunch' -> ['meal', 'lunch'] (빈 값과 중복은 제거)"""
    tags = (tag.strip() for tag in text.split(","))
    return list(dict.fromkeys(tag for tag in tags if tag))