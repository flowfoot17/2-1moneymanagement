"""반복 내역: 규칙을 등록하고 원하는 달의 거래를 생성한다."""
import calendar
from collections.abc import Iterator
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import RecurringRule, Transaction, TransactionType
from budget_app.repositories import RecurringStore, TransactionRepository
from budget_app.storage import take_next_id


class RecurringService:
    def __init__(self, datadir: Path) -> None:
        self.datadir = datadir
        self.rules = RecurringStore(datadir)
        self.transactions = TransactionRepository(datadir)

    def add(self, day: int, type_: TransactionType, category: str, amount: int,
            memo: str, tags: list[str]) -> RecurringRule:
        rule = RecurringRule(id=take_next_id(self.datadir, "next_rc", "RC"), day=day,
                             type=type_, category=category, amount=amount,
                             memo=memo, tags=tags)
        self.rules.add(rule)
        return rule

    def list_rules(self) -> Iterator[RecurringRule]:
        return self.rules.iter_all()

    def remove(self, rule_id: str) -> None:
        if not any(rule.id == rule_id for rule in self.rules.iter_all()):
            raise AppError(f"없는 반복 규칙입니다: {rule_id}", "recurring list로 확인하세요.")
        self.rules.remove(rule_id)

    def generate(self, month: str) -> tuple[int, int]:
        """(생성 건수, 이미 있어 건너뛴 건수)를 돌려준다."""
        done = {t.recurring_id for t in self.transactions.iter_all()
                if t.recurring_id and t.date.startswith(month + "-")}
        year, number = map(int, month.split("-"))
        last_day = calendar.monthrange(year, number)[1]

        rules = list(self.rules.iter_all())
        pending = [rule for rule in rules if rule.id not in done]
        new = [Transaction(
            id=take_next_id(self.datadir, "next_tx", "TX"), type=rule.type,
            date=f"{month}-{min(rule.day, last_day):02d}", amount=rule.amount,
            category=rule.category, memo=rule.memo, tags=rule.tags,
            recurring_id=rule.id) for rule in pending]
        if new:
            self.transactions.add_many(new)
        return len(new), len(rules) - len(new)