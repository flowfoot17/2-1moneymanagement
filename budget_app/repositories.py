"""파일별 읽기/쓰기를 담당하는 저장소. 업무 규칙은 판단하지 않는다."""
import heapq
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict
from itertools import chain
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Budget, RecurringRule, Transaction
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

    def add_many(self, transactions: Iterable[Transaction]) -> None:
        """기존 내용 뒤에 새 거래들을 붙여 한 번에 교체한다."""
        records = chain(iter_jsonl(self.path), (asdict(t) for t in transactions))
        atomic_write_jsonl(self.path, records)

    def change(self, target_id: str,
               apply: Callable[[Transaction], Transaction | None]) -> None:
        """target_id 거래를 apply의 결과로 바꾼다. 결과가 None이면 삭제한다."""

        def records() -> Iterator[dict]:
            found = False
            for transaction in self.iter_all():
                if transaction.id == target_id:
                    found = True
                    changed = apply(transaction)
                    if changed is None:
                        continue
                    transaction = changed
                yield asdict(transaction)
            if not found:  # 여기서 오류가 나면 임시 파일만 지워지고 원본은 그대로다.
                raise AppError(f"없는 데이터입니다: {target_id}",
                               "list 또는 search로 id를 확인하세요.")

        atomic_write_jsonl(self.path, records())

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

    def iter_all(self) -> Iterator[RecurringRule]:
        for record in iter_jsonl(self.path):
            yield RecurringRule(**record)

    def add(self, rule: RecurringRule) -> None:
        atomic_write_jsonl(self.path, chain(iter_jsonl(self.path), [asdict(rule)]))

    def remove(self, rule_id: str) -> None:
        records = (r for r in iter_jsonl(self.path) if r["id"] != rule_id)
        atomic_write_jsonl(self.path, records)

    def uses_category(self, name: str) -> bool:
        return any(r["category"] == name for r in iter_jsonl(self.path))


class BudgetStore:
    def __init__(self, datadir: Path) -> None:
        self.path = datadir / "budgets.jsonl"

    def iter_all(self) -> Iterator[Budget]:
        for record in iter_jsonl(self.path):
            yield Budget(**record)

    def find(self, month: str) -> Budget | None:
        return next((b for b in self.iter_all() if b.month == month), None)

    def save(self, budget: Budget) -> None:
        """같은 달의 예산이 있으면 덮어쓴다."""
        others = (r for r in iter_jsonl(self.path) if r["month"] != budget.month)
        atomic_write_jsonl(self.path, chain(others, [asdict(budget)]))