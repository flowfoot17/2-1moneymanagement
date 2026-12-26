"""명령어와 옵션을 정의하고 해석한다."""
import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn, TypeVar

from budget_app.backup import create_backup
from budget_app.csv_io import CsvService
from budget_app.decorators import handle_errors, log_execution, measure_time, print_error
from budget_app.errors import AppError
from budget_app.formatter import format_table
from budget_app.recurring import RecurringService
from budget_app.services import (BudgetService, CategoryService, SearchFilter,
                                 TransactionService)
from budget_app.storage import ensure_data_files
from budget_app.validators import (parse_tags, validate_amount, validate_date,
                                   validate_day, validate_month, validate_type)

T = TypeVar("T")


class KoreanArgumentParser(argparse.ArgumentParser):
    """사용법 오류를 [오류]/[힌트] 형식으로 출력하는 파서."""

    def error(self, message: str) -> NoReturn:
        print_error(f"명령어 사용법이 올바르지 않습니다: {message}",
                    f"{self.prog} --help 로 사용법을 확인하세요.")
        sys.exit(2)


def build_common_parser() -> argparse.ArgumentParser:
    """모든 명령이 함께 쓰는 옵션."""
    common = argparse.ArgumentParser(add_help=False)
    # SUPPRESS: 옵션을 안 쓰면 값을 만들지 않아, 명령어 앞에 쓴 값이 덮어써지지 않는다.
    common.add_argument("--datadir", type=Path, default=argparse.SUPPRESS,
                        help="저장 폴더 (기본값: ./data)")
    common.add_argument("--verbose", action="store_true", default=argparse.SUPPRESS,
                        help="실행 시간 출력")
    return common


def add_command(subparsers: argparse._SubParsersAction, name: str, description: str,
                common: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """명령 하나를 등록한다."""
    return subparsers.add_parser(name, help=description, description=description,
                                 parents=[common])


def build_parser() -> argparse.ArgumentParser:
    common = build_common_parser()
    parser = KoreanArgumentParser(prog="budget_app", description="나만의 용돈 기입장",
                                  parents=[common])
    commands = parser.add_subparsers(dest="command", metavar="<command>")

    add_command(commands, "add", "거래 추가 (대화형)", common)

    p = add_command(commands, "list", "거래 목록 (최신순)", common)
    p.add_argument("--limit", type=int, default=10, help="출력 건수 (기본값: 10)")

    p = add_command(commands, "search", "거래 검색", common)
    p.add_argument("--from", dest="date_from", help="시작일 YYYY-MM-DD")
    p.add_argument("--to", dest="date_to", help="종료일 YYYY-MM-DD")
    p.add_argument("--category", help="카테고리")
    p.add_argument("--type", choices=["income", "expense"], help="거래 타입")
    p.add_argument("--q", help="메모 키워드")
    p.add_argument("--tag", help="태그")
    p.add_argument("--limit", type=int, default=100, help="출력 건수 (기본값: 100)")

    p = add_command(commands, "summary", "월별 요약", common)
    p.add_argument("--month", required=True, help="YYYY-MM")
    p.add_argument("--top", type=int, default=3, help="지출 카테고리 순위 수 (기본값: 3)")

    p = add_command(commands, "budget", "예산 설정/조회", common)
    budget = p.add_subparsers(dest="action", metavar="<action>", required=True)
    p = add_command(budget, "set", "월 예산 설정", common)
    p.add_argument("--month", required=True, help="YYYY-MM")
    p.add_argument("--amount", type=int, required=True, help="예산 금액")
    p = add_command(budget, "show", "예산 조회", common)
    p.add_argument("--month", help="YYYY-MM (생략하면 전체)")

    p = add_command(commands, "category", "카테고리 관리", common)
    category = p.add_subparsers(dest="action", metavar="<action>", required=True)
    add_command(category, "add", "카테고리 추가 (대화형)", common)
    add_command(category, "list", "카테고리 목록", common)
    add_command(category, "remove", "카테고리 삭제 (대화형)", common)

    p = add_command(commands, "update", "거래 수정", common)
    p.add_argument("--id", required=True, help="거래 id")
    p.add_argument("--date", help="YYYY-MM-DD")
    p.add_argument("--type", choices=["income", "expense"], help="거래 타입")
    p.add_argument("--category", help="카테고리")
    p.add_argument("--amount", type=int, help="금액")
    p.add_argument("--memo", help="메모")
    p.add_argument("--tags", help="쉼표로 구분한 태그")

    p = add_command(commands, "delete", "거래 삭제", common)
    p.add_argument("--id", required=True, help="거래 id")

    p = add_command(commands, "import", "CSV 가져오기", common)
    p.add_argument("--from", dest="source", type=Path, required=True, help="CSV 파일")

    p = add_command(commands, "export", "CSV 내보내기", common)
    p.add_argument("--out", type=Path, required=True, help="저장할 CSV 파일")
    p.add_argument("--month", help="YYYY-MM")
    p.add_argument("--from", dest="date_from", help="시작일 YYYY-MM-DD")
    p.add_argument("--to", dest="date_to", help="종료일 YYYY-MM-DD")

    add_command(commands, "backup", "데이터 백업", common)

    p = add_command(commands, "recurring", "반복 내역 관리", common)
    recurring = p.add_subparsers(dest="action", metavar="<action>", required=True)
    add_command(recurring, "add", "반복 규칙 추가 (대화형)", common)
    add_command(recurring, "list", "반복 규칙 목록", common)
    p = add_command(recurring, "remove", "반복 규칙 삭제", common)
    p.add_argument("--id", required=True, help="규칙 id")
    p = add_command(recurring, "generate", "해당 월의 반복 내역 생성", common)
    p.add_argument("--month", required=True, help="YYYY-MM")

    return parser


def run_category(args: argparse.Namespace) -> int:
    service = CategoryService(args.datadir)
    if args.action == "list":
        for name in service.list_names():
            print(f"- {name}")
    elif args.action == "add":
        name = service.add(input("카테고리명: "))
        print(f"[저장 완료] category={name}")
    else:
        name = service.remove(input("삭제할 카테고리명: "))
        print(f"[삭제 완료] category={name}")
    return 0


def ask(prompt: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 입력될 때까지 해당 항목만 다시 묻는다."""
    while True:
        try:
            return parse(input(prompt))
        except AppError as e:
            print_error(e.message, e.hint)


def run_add(args: argparse.Namespace) -> int:
    service = TransactionService(args.datadir)
    date = ask("날짜(YYYY-MM-DD): ", validate_date)
    type_ = ask("타입(income/expense): ", validate_type)
    category = ask("카테고리: ", service.check_category)
    amount = ask("금액(양수): ", validate_amount)
    memo = input("메모(선택): ").strip()
    tags = parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
    transaction = service.add(date, type_, category, amount, memo, tags)
    print(f"[저장 완료] id={transaction.id}")
    return 0


def run_list(args: argparse.Namespace) -> int:
    transactions = TransactionService(args.datadir).list_latest(args.limit)
    if not transactions:
        print("데이터 없음")
    else:
        print(format_table(transactions))
    return 0


def run_search(args: argparse.Namespace) -> int:
    condition = SearchFilter(
        date_from=None if args.date_from is None else validate_date(args.date_from),
        date_to=None if args.date_to is None else validate_date(args.date_to),
        category=None if args.category is None else args.category.strip().lower(),
        type=args.type,
        q=args.q,
        tag=None if args.tag is None else args.tag.strip(),
    )
    found, total = TransactionService(args.datadir).search(condition, args.limit)
    if not found:
        print("데이터 없음")
        return 0
    print(format_table(found))
    if total > len(found):
        print(f"[안내] 전체 {total}건 중 {len(found)}건 표시 (--limit으로 조정)")
    return 0


def run_update(args: argparse.Namespace) -> int:
    service = TransactionService(args.datadir)
    changes: dict[str, object] = {}
    if args.date is not None:
        changes["date"] = validate_date(args.date)
    if args.type is not None:
        changes["type"] = validate_type(args.type)
    if args.category is not None:
        changes["category"] = service.check_category(args.category)
    if args.amount is not None:
        changes["amount"] = validate_amount(str(args.amount))
    if args.memo is not None:
        changes["memo"] = args.memo.strip()
    if args.tags is not None:
        changes["tags"] = parse_tags(args.tags)
    if not changes:
        print_error("수정할 항목이 없습니다.", "예: update --id TX-000001 --amount 18000")
        return 2
    service.update(args.id, changes)
    print(f"[수정 완료] id={args.id}")
    return 0


def run_delete(args: argparse.Namespace) -> int:
    TransactionService(args.datadir).delete(args.id)
    print(f"[삭제 완료] id={args.id}")
    return 0


def run_budget(args: argparse.Namespace) -> int:
    service = BudgetService(args.datadir)
    month = None if args.month is None else validate_month(args.month)
    if args.action == "set":
        amount = validate_amount(str(args.amount))
        service.set_budget(month, amount)
        print(f"[저장 완료] {month} 예산 {amount}원")
        return 0
    budgets = service.list_budgets(month)
    if not budgets:
        print("데이터 없음")
    for budget in budgets:
        print(f"{budget.month} 예산 {budget.amount}원")
    return 0


def run_summary(args: argparse.Namespace) -> int:
    summary = BudgetService(args.datadir).summarize(validate_month(args.month), args.top)
    if summary.count == 0:
        print("데이터 없음")
    else:
        print(f"총 수입: {summary.income}원")
        print(f"총 지출: {summary.expense}원")
        print(f"잔액: {summary.balance}원")
    if summary.budget is not None:
        print(f"예산: {summary.budget}원 (사용률 {summary.usage_rate:.1f}%)")
        if summary.expense > summary.budget:
            print(f"[경고] 예산을 {summary.expense - summary.budget}원 초과했습니다.")
    if summary.top:
        print(f"지출 TOP {args.top}")
        for rank, (category, amount) in enumerate(summary.top, start=1):
            print(f"{rank}) {category} {amount}원")
    return 0


def run_import(args: argparse.Namespace) -> int:
    result = CsvService(args.datadir).import_file(args.source)
    for reason in result.skipped:
        print(f"[건너뜀] {reason}")
    print(f"[완료] imported={result.imported}, skipped={len(result.skipped)}")
    return 0


def run_export(args: argparse.Namespace) -> int:
    has_range = args.date_from is not None or args.date_to is not None
    if args.month is not None and not has_range:
        month = validate_month(args.month)
        # 문자열 비교이므로 -31은 그 달의 모든 날짜를 포함한다.
        condition = SearchFilter(date_from=f"{month}-01", date_to=f"{month}-31")
    elif args.month is None and args.date_from is not None and args.date_to is not None:
        condition = SearchFilter(date_from=validate_date(args.date_from),
                                 date_to=validate_date(args.date_to))
        if condition.date_from > condition.date_to:
            raise AppError("시작일이 종료일보다 늦습니다.", "--from과 --to의 순서를 확인하세요.")
    else:
        print_error("내보낼 기간을 지정하세요.",
                    "--month 2024-01 또는 --from 2024-01-01 --to 2024-01-31 중 하나만 사용")
        return 2
    count = CsvService(args.datadir).export(args.out, condition)
    print(f"[완료] {args.out} ({count} records)")
    return 0


def run_backup(args: argparse.Namespace) -> int:
    print(f"[완료] {create_backup(args.datadir)}")
    return 0


def run_recurring(args: argparse.Namespace) -> int:
    service = RecurringService(args.datadir)
    if args.action == "add":
        checker = TransactionService(args.datadir)
        day = ask("매월 며칠(1-31): ", validate_day)
        type_ = ask("타입(income/expense): ", validate_type)
        category = ask("카테고리: ", checker.check_category)
        amount = ask("금액(양수): ", validate_amount)
        memo = input("메모(선택): ").strip()
        tags = parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
        rule = service.add(day, type_, category, amount, memo, tags)
        print(f"[저장 완료] id={rule.id}")
    elif args.action == "list":
        count = 0
        for r in service.list_rules():
            count += 1
            print(f"{r.id} | 매월 {r.day}일 | {r.type} | {r.category} | {r.amount} | {r.memo}")
        if count == 0:
            print("데이터 없음")
    elif args.action == "remove":
        service.remove(args.id)
        print(f"[삭제 완료] id={args.id}")
    else:
        generated, skipped = service.generate(validate_month(args.month))
        print(f"[완료] generated={generated}, skipped={skipped}")
    return 0


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "add": run_add,
    "list": run_list,
    "search": run_search,
    "summary": run_summary,
    "budget": run_budget,
    "category": run_category,
    "update": run_update,
    "delete": run_delete,
    "import": run_import,
    "export": run_export,
    "backup": run_backup,
    "recurring": run_recurring,
}


@handle_errors
@log_execution
@measure_time
def run_command(args: argparse.Namespace) -> int:
    """저장 파일을 준비하고 명령에 맞는 함수를 실행한다."""
    ensure_data_files(args.datadir)
    return HANDLERS[args.command](args)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.datadir = getattr(args, "datadir", Path("data"))
    args.verbose = getattr(args, "verbose", False)

    if args.command is None:
        parser.print_help()
        return 0

    return run_command(args)