"""업무 규칙을 담당한다. input()과 print()는 쓰지 않는다."""
import heapq
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from budget_app.errors import AppError
from budget_app.models import Budget, Transaction, TransactionType
from budget_app.repositories import (BudgetStore, CategoryStore, RecurringStore,
                                     TransactionRepository, newest_key)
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


@dataclass
class SearchFilter:
    """검색 조건. 값이 없는 조건은 확인하지 않는다."""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: str | None = None
    q: str | None = None
    tag: str | None = None

    def matches(self, t: Transaction) -> bool:
        """지정한 조건을 모두 만족해야 True (AND)."""
        return (
            (self.date_from is None or t.date >= self.date_from)
            and (self.date_to is None or t.date <= self.date_to)
            and (self.category is None or t.category == self.category)
            and (self.type is None or t.type == self.type)
            and (self.q is None or self.q.casefold() in t.memo.casefold())
            and (self.tag is None or self.tag in t.tags)
        )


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

    def search(self, condition: SearchFilter, limit: int) -> tuple[list[Transaction], int]:
        """(최신순 limit건, 조건에 맞는 전체 건수)를 돌려준다."""
        if limit <= 0:
            raise AppError("--limit은 1 이상이어야 합니다.", "예: --limit 10")
        if condition.date_from and condition.date_to and condition.date_from > condition.date_to:
            raise AppError("시작일이 종료일보다 늦습니다.", "--from과 --to의 순서를 확인하세요.")
        total = 0

        def matched() -> Iterator[Transaction]:
            nonlocal total
            for transaction in self.transactions.iter_all():
                if condition.matches(transaction):
                    total += 1
                    yield transaction

        found = heapq.nlargest(limit, matched(), key=newest_key)
        return found, total

    def update(self, target_id: str, changes: dict[str, Any]) -> None:
        """검증을 마친 값만 받아 지정한 필드를 바꾼다."""
        self.transactions.change(target_id, lambda t: replace(t, **changes))

    def delete(self, target_id: str) -> None:
        self.transactions.change(target_id, lambda t: None)


@dataclass
class MonthlySummary:
    month: str
    count: int
    income: int
    expense: int
    top: list[tuple[str, int]]
    budget: int | None

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def usage_rate(self) -> float | None:
        if self.budget is None:
            return None
        return self.expense / self.budget * 100


class BudgetService:
    def __init__(self, datadir: Path) -> None:
        self.budgets = BudgetStore(datadir)
        self.transactions = TransactionRepository(datadir)

    def set_budget(self, month: str, amount: int) -> None:
        self.budgets.save(Budget(month=month, amount=amount))

    def list_budgets(self, month: str | None) -> list[Budget]:
        found = (b for b in self.budgets.iter_all() if month is None or b.month == month)
        return sorted(found, key=lambda b: b.month)

    def summarize(self, month: str, top: int) -> MonthlySummary:
        if top <= 0:
            raise AppError("--top은 1 이상이어야 합니다.", "예: --top 3")
        count = income = expense = 0
        by_category: dict[str, int] = {}
        for t in self.transactions.iter_all():  # 한 줄씩 읽으며 합계만 누적한다.
            if not t.date.startswith(month + "-"):
                continue
            count += 1
            if t.type == "income":
                income += t.amount
            else:
                expense += t.amount
                by_category[t.category] = by_category.get(t.category, 0) + t.amount
        ranked = sorted(by_category.items(), key=lambda item: (-item[1], item[0]))
        budget = self.budgets.find(month)
        return MonthlySummary(month, count, income, expense, ranked[:top],
                              None if budget is None else budget.amount)