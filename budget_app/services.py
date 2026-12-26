"""업무 규칙을 담당한다. input()과 print()는 쓰지 않는다."""
from collections.abc import Iterator
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Transaction, TransactionType
from budget_app.repositories import CategoryStore, RecurringStore, TransactionRepository
from budget_app.storage import take_next_id
from budget_app.validators import validate_category_name


class CategoryService:
    def __init__(self, datadir: Path) -> None:
        self.categories = CategoryStore(datadir)
        self.transactions = TransactionRepository(datadir)
        self.recurring = RecurringStore(datadir)

    def list_names(self) -> Iterator[str]:
        return self.categories.iter_names()

    def add(self, text: str) -> str:
        name = validate_category_name(text)
        if self.categories.exists(name):
            raise AppError(f"이미 있는 카테고리입니다: {name}",
                           "category list로 확인하세요.")
        self.categories.add(name)
        return name

    def remove(self, text: str) -> str:
        name = validate_category_name(text)
        if not self.categories.exists(name):
            raise AppError(f"없는 카테고리입니다: {name}", "category list로 확인하세요.")
        if self.transactions.uses_category(name):
            raise AppError(f"거래에서 사용 중인 카테고리입니다: {name}",
                           "해당 거래를 수정하거나 삭제한 뒤 다시 시도하세요.")
        if self.recurring.uses_category(name):
            raise AppError(f"반복 규칙에서 사용 중인 카테고리입니다: {name}",
                           "해당 반복 규칙을 삭제한 뒤 다시 시도하세요.")
        self.categories.remove(name)
        return name


class TransactionService:
    def __init__(self, datadir: Path) -> None:
        self.datadir = datadir
        self.categories = CategoryStore(datadir)
        self.transactions = TransactionRepository(datadir)

    def check_category(self, text: str) -> str:
        name = validate_category_name(text)
        if not self.categories.exists(name):
            registered = ", ".join(self.categories.iter_names())
            raise AppError(f"등록되지 않은 카테고리입니다: {name}",
                           f"등록된 카테고리: {registered} (새로 만들기: category add)")
        return name

    def add(self, date: str, type_: TransactionType, category: str, amount: int,
            memo: str, tags: list[str]) -> Transaction:
        """검증을 마친 값을 받아 id를 발급하고 저장한다."""
        transaction = Transaction(
            id=take_next_id(self.datadir, "next_tx", "TX"), type=type_, date=date,
            amount=amount, category=category, memo=memo, tags=tags)
        self.transactions.add(transaction)
        return transaction

    def list_latest(self, limit: int) -> list[Transaction]:
        if limit <= 0:
            raise AppError("--limit은 1 이상이어야 합니다.", "예: --limit 10")
        return self.transactions.latest(limit)