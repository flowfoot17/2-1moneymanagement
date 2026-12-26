"""데이터의 모양을 정의한다. 입출력은 하지 않는다."""
from dataclasses import dataclass, field
from typing import Literal

TransactionType = Literal["income", "expense"]


@dataclass
class Transaction:
    id: str
    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)
    recurring_id: str | None = None


@dataclass
class Budget:
    month: str
    amount: int


@dataclass
class RecurringRule:
    id: str
    day: int
    type: TransactionType
    category: str
    amount: int
    memo: str = ""
    tags: list[str] = field(default_factory=list)