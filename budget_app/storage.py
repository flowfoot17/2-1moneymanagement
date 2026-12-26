"""파일 저장 계층: JSONL 스트리밍 읽기, 원자적 쓰기, 초기 파일 생성."""
import json
import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from budget_app.errors import AppError

Record = dict[str, Any]

DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")
DATA_FILES = ("transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl")


def iter_jsonl(path: Path) -> Iterator[Record]:
    """파일을 한 줄씩 읽어 하나씩 돌려준다. 손상된 줄을 만나면 중단한다."""
    if not path.exists():
        return
    number = 0
    try:
        with path.open(encoding="utf-8-sig") as f:
            for number, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("JSON 객체가 아닙니다.")
                yield record
    except ValueError as e:  # JSON 형식 오류, 인코딩 오류 포함
        place = f"{number}번째 줄" if isinstance(e, json.JSONDecodeError) else "내용"
        raise AppError(f"{path.name} 파일의 {place}이 손상되었습니다.",
                       f"{path} 파일을 확인하거나 백업에서 복구하세요.") from None


def atomic_write_text(path: Path, chunks: Iterable[str]) -> None:
    """임시 파일에 모두 쓴 뒤 한 번에 교체한다. 실패하면 원본은 그대로다."""
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            for chunk in chunks:
                f.write(chunk)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)  # 교체에 성공했다면 이미 없는 파일이다.


def atomic_write_jsonl(path: Path, records: Iterable[Record]) -> None:
    atomic_write_text(path, (json.dumps(r, ensure_ascii=False) + "\n" for r in records))


def max_id_number(path: Path) -> int:
    """'TX-000012' 형태의 id 중 가장 큰 번호를 찾는다."""
    largest = 0
    for record in iter_jsonl(path):
        number = str(record.get("id", "")).rpartition("-")[2]
        if number.isdecimal():
            largest = max(largest, int(number))
    return largest


def ensure_data_files(datadir: Path) -> None:
    """저장 폴더와 파일이 없으면 만든다. 기존 데이터는 건드리지 않는다."""
    datadir.mkdir(parents=True, exist_ok=True)
    for name in DATA_FILES:
        (datadir / name).touch(exist_ok=True)

    categories = datadir / "categories.jsonl"
    if next(iter_jsonl(categories), None) is None:
        atomic_write_jsonl(categories, ({"name": name} for name in DEFAULT_CATEGORIES))

    meta = datadir / "meta.json"
    if not meta.exists():
        numbers = {"next_tx": max_id_number(datadir / "transactions.jsonl") + 1,
                   "next_rc": max_id_number(datadir / "recurring.jsonl") + 1}
        atomic_write_text(meta, [json.dumps(numbers)])


def take_next_id(datadir: Path, key: str, prefix: str) -> str:
    """meta.json의 번호를 하나 사용해 id를 만든다. 번호를 먼저 저장해 재사용을 막는다."""
    meta = datadir / "meta.json"
    try:
        numbers = json.loads(meta.read_text(encoding="utf-8-sig"))
        number = int(numbers[key])
    except (ValueError, KeyError, TypeError):
        raise AppError("meta.json 파일이 손상되었습니다.",
                       f"{meta} 파일을 삭제하면 다음 실행에서 다시 만듭니다.") from None
    numbers[key] = number + 1
    atomic_write_text(meta, [json.dumps(numbers)])
    return f"{prefix}-{number:06d}"
