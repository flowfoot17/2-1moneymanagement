"""명령어와 옵션을 정의하고 해석한다."""
import argparse
import sys
from pathlib import Path
from typing import NoReturn

from budget_app.decorators import handle_errors, log_execution, measure_time, print_error
from budget_app.errors import AppError
from budget_app.services import CategoryService
from budget_app.storage import ensure_data_files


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


@handle_errors
@log_execution
@measure_time
def run_command(args: argparse.Namespace) -> int:
    """명령을 실행한다. 다음 단계부터 여기에 명령별 처리를 연결한다."""
    ensure_data_files(args.datadir)
    if args.command == "category":
        return run_category(args)
    raise AppError(f"'{args.command}' 명령은 아직 구현 전입니다.", "다음 단계에서 추가합니다.")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.datadir = getattr(args, "datadir", Path("data"))
    args.verbose = getattr(args, "verbose", False)

    if args.command is None:
        parser.print_help()
        return 0

    return run_command(args)
