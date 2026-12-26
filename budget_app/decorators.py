"""모든 명령에 공통인 기능: 예외 처리, 실행 로그, 실행 시간 측정."""
import argparse
import sys
import time
from collections.abc import Callable
from datetime import datetime
from functools import wraps
from typing import Concatenate, ParamSpec

from budget_app.errors import AppError

P = ParamSpec("P")
# 명령 함수의 모양: 첫 번째 인자는 args, 반환값은 종료 코드(int)
Command = Callable[Concatenate[argparse.Namespace, P], int]


def print_error(message: str, hint: str) -> None:
    print(f"[오류] {message}", file=sys.stderr)
    print(f"[힌트] {hint}", file=sys.stderr)


def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    """예외를 스택트레이스 대신 [오류]/[힌트]와 종료 코드로 바꾼다."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as e:
            print_error(e.message, e.hint)
            return 1
        except (KeyboardInterrupt, EOFError):
            print_error("입력이 중단되었습니다.", "명령을 다시 실행하세요.")
            return 130
        except OSError as e:
            print_error(f"파일을 처리할 수 없습니다: {e}", "경로와 접근 권한을 확인하세요.")
            return 1
        except Exception as e:
            print_error(f"예상하지 못한 문제가 발생했습니다 ({type(e).__name__}).",
                        "입력값과 데이터 파일을 확인하세요.")
            return 1

    return wrapper


def write_log(args: argparse.Namespace, result: str) -> None:
    """로그에는 명령 이름과 결과만 남긴다. 거래 내용은 남기지 않는다."""
    name = " ".join(filter(None, [args.command, getattr(args, "action", None)]))
    try:
        args.datadir.mkdir(parents=True, exist_ok=True)
        with (args.datadir / "app.log").open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {name} {result}\n")
    except OSError:
        pass  # 로그를 못 써도 명령은 계속 실행한다.


def log_execution(func: Command[P]) -> Command[P]:
    """명령 이름과 성공/실패를 app.log에 기록한다."""

    @wraps(func)
    def wrapper(args: argparse.Namespace, *rest: P.args, **kwargs: P.kwargs) -> int:
        result = "FAIL"
        try:
            code = func(args, *rest, **kwargs)
            if code == 0:
                result = "OK"
            return code
        finally:
            write_log(args, result)

    return wrapper


def measure_time(func: Command[P]) -> Command[P]:
    """--verbose일 때 실행 시간을 출력한다."""

    @wraps(func)
    def wrapper(args: argparse.Namespace, *rest: P.args, **kwargs: P.kwargs) -> int:
        start = time.perf_counter()
        try:
            return func(args, *rest, **kwargs)
        finally:
            if args.verbose:
                print(f"[실행 시간] {time.perf_counter() - start:.4f}초")

    return wrapper
