"""파일별 읽기/쓰기를 담당하는 저장소. 업무 규칙은 판단하지 않는다."""
from collections.abc import Iterator
from itertools import chain
from pathlib import Path

from budget_app.storage import atomic_write_jsonl, iter_jsonl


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

    def uses_category(self, name: str) -> bool:
        return any(r["category"] == name for r in iter_jsonl(self.path))


class RecurringStore:
    def __init__(self, datadir: Path) -> None:
        self.path = datadir / "recurring.jsonl"

    def uses_category(self, name: str) -> bool:
        return any(r["category"] == name for r in iter_jsonl(self.path))
