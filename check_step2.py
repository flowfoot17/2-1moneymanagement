"""2단계 확인용 임시 파일 (커밋하지 않는다)."""
from budget_app.errors import AppError
from budget_app.models import Transaction
from budget_app.validators import parse_tags, validate_amount, validate_date, validate_type

print(Transaction("TX-000001", "expense", "2024-01-15", 15000, "food"))
print(parse_tags("meal, lunch,, meal"))

cases = [
    (validate_date, "2024-01-15"),
    (validate_date, "2024-13-40"),
    (validate_date, "2024-1-5"),
    (validate_amount, "15000"),
    (validate_amount, "-100"),
    (validate_amount, "0"),
    (validate_type, "expense"),
    (validate_type, "money"),
]
for func, value in cases:
    try:
        print(f"통과 {func.__name__}({value!r}) -> {func(value)!r}")
    except AppError as e:
        print(f"거부 {func.__name__}({value!r}) -> {e.message}")