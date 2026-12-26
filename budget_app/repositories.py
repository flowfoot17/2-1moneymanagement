"""파일별 읽기/쓰기를 담당하는 저장소. 업무 규칙은 판단하지 않는다."""
import heapq
from collections.abc import Iterator
from dataclasses import asdict
from itertools import chain
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Transaction
from budget_app.storage import atomic_write_jsonl, iter_jsonl


def newest_key(transaction: Transaction) -> tuple[str, int]:
    """최신순 정렬 기준: 날짜, 그다음 id 번호."""
    return transaction.date, int(transaction.id.rpartition("-")[2])


class CategoryStore:
    def __init__(self, datadir: Path) -> None:
        self.path = datadir / "categories.jsonl"

    def iter_names(self) -> Iterator[str]:
        for record in iter_jsonl(self.path):
            yield record["name"]

    def exists(self, name: str) -> bool:
        return any(saved == name for saved in self.iter_names())

    def add(self, name: str) -> None:
        records = chain(iter_jsonl(self.path), [{"name": name}])
        atomic_write_jsonl(self.path, records)

    def remove(self, name: str) -> None:
        records = (r for r in iter_jsonl(self.path) if r["name"] != name)
        atomic_write_jsonl(self.path, records)


class TransactionRepository:
    def __init__(self, datadir: Path) -> None:
        self.path = datadir / "transactions.jsonl"

    def iter_all(self) -> Iterator[Transaction]:
        for record in iter_jsonl(self.path):
            try:
                yield Transaction(**record)
            except TypeError:
                raise AppError("거래 데이터의 항목이 올바르지 않습니다.",
                               f"{self.path} 파일을 확인하세요.") from None

    def latest(self, limit: int) -> list[Transaction]:
        """전체를 올리지 않고 최신 limit건만 메모리에 유지한다."""
        return heapq.nlargest(limit, self.iter_all(), key=newest_key)

    def add(self, transaction: Transaction) -> None:
        records = chain(iter_jsonl(self.path), [asdict(transaction)])
        atomic_write_jsonl(self.path, records)

    def uses_category(self, name: str) -> bool:
        return any(r["category"] == name for r in iter_jsonl(self.path))


class RecurringStore:
    def __init__(self, datadir: Path) -> None:
        self.path = datadir / "recurring.jsonl"

    def uses_category(self, name: str) -> bool:
        return any(r["category"] == name for r in iter_jsonl(self.path))
