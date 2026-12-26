"""콘솔 출력용 테이블 정렬. 한글처럼 폭이 넓은 글자는 2칸으로 계산한다."""
import unicodedata

from budget_app.models import Transaction

HEADERS = ["ID", "날짜", "타입", "카테고리", "금액", "메모", "태그"]
AMOUNT_COLUMN = 4


def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def pad(text: str, width: int, right: bool = False) -> str:
    space = " " * (width - display_width(text))
    return space + text if right else text + space


def format_table(transactions: list[Transaction]) -> str:
    rows = [HEADERS]
    for t in transactions:
        cells = [t.id, t.date, t.type, t.category, str(t.amount), t.memo, ",".join(t.tags)]
        rows.append([" ".join(cell.splitlines()) for cell in cells])  # 줄바꿈 제거
    widths = [max(display_width(row[i]) for row in rows) for i in range(len(HEADERS))]
    return "\n".join(
        " | ".join(pad(cell, widths[i], right=i == AMOUNT_COLUMN) for i, cell in enumerate(row))
        for row in rows)