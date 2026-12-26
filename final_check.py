"""전체 기능 점검 스크립트. 임시 폴더만 사용하므로 내 data 폴더는 바뀌지 않는다."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

results: list[bool] = []


def check(name: str, args: str, expect: str, code: int = 0, text: str = "") -> None:
    done = subprocess.run(
        [sys.executable, "-m", "budget_app", "--datadir", str(data), *args.split()],
        input=text, capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    output = done.stdout + done.stderr
    ok = done.returncode == code and expect in output and "Traceback" not in output
    results.append(ok)
    print(f"{'통과' if ok else '실패'}  {name}")
    if not ok:
        print(f"      종료 코드 {done.returncode} (예상 {code})\n{output}")


with tempfile.TemporaryDirectory() as folder:
    data = Path(folder) / "data"
    out = "out.csv"
    os.environ["PYTHONPATH"] = str(Path(__file__).resolve().parent)
    os.chdir(folder)

    for command in ("add", "list", "search", "summary", "budget set", "budget show",
                    "category add", "category list", "category remove", "update", "delete",
                    "import", "export", "backup", "recurring add", "recurring list",
                    "recurring remove", "recurring generate"):
        check(f"--help: {command}", f"{command} --help", "usage")

    check("기본 카테고리", "category list", "food")
    check("카테고리 추가", "category add", "저장 완료", text="hobby\n")
    check("중복 거부", "category add", "이미 있는", 1, "hobby\n")
    check("카테고리 삭제", "category remove", "삭제 완료", text="hobby\n")
    check("거래 추가(재입력 포함)", "add", "TX-000001",
          text="2024-13-40\n2024-01-15\nexpense\nfood\n-1\n15000\nlunch\nmeal\n")
    check("목록", "list --limit 1", "TX-000001")
    check("검색", "search --tag meal --q lunch --type expense", "TX-000001")
    check("사용 중 카테고리 삭제 차단", "category remove", "사용 중", 1, "food\n")
    check("수정", "update --id TX-000001 --amount 20000", "수정 완료")
    check("없는 id 수정", "update --id TX-999999 --amount 1", "없는 데이터", 1)
    check("예산 설정", "budget set --month 2024-01 --amount 10000", "저장 완료")
    check("예산 조회", "budget show", "10000")
    check("요약과 초과 경고", "summary --month 2024-01", "경고")
    check("데이터 없는 달", "summary --month 2030-01", "데이터 없음")
    check("내보내기", f"export --out {out} --month 2024-01", "1 records")
    check("가져오기", f"import --from {out}", "imported=1, skipped=0")
    check("기간 없는 내보내기", f"export --out {out}", "오류", 2)
    check("삭제", "delete --id TX-000001", "삭제 완료")
    check("없는 id 삭제", "delete --id TX-000001", "없는 데이터", 1)
    check("백업", "backup", "backup-")
    check("반복 등록", "recurring add", "RC-000001", text="31\nexpense\nrent\n500\nrent\n\n")
    check("반복 목록", "recurring list", "RC-000001")
    check("반복 생성", "recurring generate --month 2024-02", "generated=1")
    check("중복 생성 방지", "recurring generate --month 2024-02", "skipped=1")
    check("반복 삭제", "recurring remove --id RC-000001", "삭제 완료")
    check("말일 처리", "list", "2024-02-29")
    leftover = list(data.rglob("*.tmp"))
    results.append(not leftover)
    print(f"{'통과' if not leftover else '실패'}  저장 원자성: 남은 임시 파일 {len(leftover)}개")
    (data / "transactions.jsonl").write_text("{broken\n", encoding="utf-8")
    check("손상 파일 안내", "list", "손상", 1)
    os.chdir(Path(__file__).resolve().parent)

print(f"\n결과: {sum(results)}/{len(results)} 통과")
sys.exit(0 if all(results) else 1)