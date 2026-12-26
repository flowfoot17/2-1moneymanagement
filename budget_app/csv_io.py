"""거래를 CSV로 내보내고 가져온다."""
import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Transaction
from budget_app.services import SearchFilter, TransactionService
from budget_app.storage import DATA_FILES, atomic_write_text, take_next_id
from budget_app.validators import parse_tags, validate_amount, validate_date, validate_type

COLUMNS = ("date", "type", "category", "amount", "memo", "tags")
REQUIRED = ("date", "type", "category", "amount")


@dataclass
class ImportResult:
    imported: int = 0
    skipped: list[str] = field(default_factory=list)


def to_csv_line(values: list[object]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerow(values)
    return buffer.getvalue()


class CsvService:
    def __init__(self, datadir: Path) -> None:
        self.datadir = datadir
        self.service = TransactionService(datadir)

    def export(self, out: Path, condition: SearchFilter) -> int:
        """조건에 맞는 거래를 저장 순서대로 한 줄씩 쓴다. 건수를 돌려준다."""
        self._protect_data_files(out)
        count = 0

        def lines() -> Iterator[str]:
            nonlocal count
            yield to_csv_line(list(COLUMNS))
            for t in self.service.transactions.iter_all():
                if condition.matches(t):
                    count += 1
                    yield to_csv_line([t.date, t.type, t.category, t.amount,
                                       t.memo, ",".join(t.tags)])

        atomic_write_text(out, lines())
        return count

    def _protect_data_files(self, out: Path) -> None:
        for name in (*DATA_FILES, "meta.json", "app.log"):
            data_file = self.datadir / name
            if out.resolve() == data_file.resolve() or (out.exists() and out.samefile(data_file)):
                raise AppError("저장 데이터 파일에는 내보낼 수 없습니다.",
                               "다른 파일명을 지정하세요. 예: export.csv")

    def import_file(self, source: Path) -> ImportResult:
        """정상 행만 모아 한 번의 원자적 쓰기로 반영한다."""
        if not source.is_file():
            raise AppError(f"CSV 파일을 찾을 수 없습니다: {source}", "경로와 파일명을 확인하세요.")
        result = ImportResult()
        try:
            with source.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
                if missing:
                    raise AppError(f"CSV 헤더에 필수 항목이 없습니다: {', '.join(missing)}",
                                   f"첫 줄 예: {','.join(COLUMNS)}")
                self.service.transactions.add_many(self._valid_rows(reader, result))
        except (UnicodeDecodeError, csv.Error):
            raise AppError("CSV 파일을 읽을 수 없습니다.",
                           "UTF-8 CSV 형식으로 저장했는지 확인하세요.") from None
        return result

    def _valid_rows(self, reader: csv.DictReader,
                    result: ImportResult) -> Iterator[Transaction]:
        for row in reader:
            try:
                if None in row:
                    raise AppError("열이 헤더보다 많습니다.", "쉼표가 있는 값은 따옴표로 감싸세요.")
                date = validate_date(row["date"] or "")
                type_ = validate_type(row["type"] or "")
                category = self.service.check_category(row["category"] or "")
                amount = validate_amount(row["amount"] or "")
            except AppError as e:
                result.skipped.append(f"{reader.line_num}번째 줄: {e.message}")
                continue
            result.imported += 1
            yield Transaction(
                id=take_next_id(self.datadir, "next_tx", "TX"), type=type_, date=date,
                amount=amount, category=category, memo=(row.get("memo") or "").strip(),
                tags=parse_tags(row.get("tags") or ""))