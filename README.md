# 나만의 용돈 기입장 (budget_app)

파일 기반 콘솔 가계부입니다. 목표는 기능의 수가 아니라 **예외 상황에서도 데이터가 안전한 작은 서비스**입니다.

> 이 문서는 PRD(제품 요구사항 문서)를 겸합니다. Python 3.10 이상에서 표준 라이브러리만으로 실행합니다.

## 목차

1. [목표와 제약](#1-목표와-제약)
2. [실행 방법](#2-실행-방법)
3. [명령어 명세](#3-명령어-명세)
4. [데이터 모델과 입력 검증](#4-데이터-모델과-입력-검증)
5. [저장 정책](#5-저장-정책)
6. [CSV 스키마 (import/export)](#6-csv-스키마-importexport)
7. [예외 처리와 종료 코드](#7-예외-처리와-종료-코드)
8. [아키텍처](#8-아키텍처)
9. [스트리밍(제너레이터)](#9-스트리밍제너레이터)
10. [데코레이터](#10-데코레이터)
11. [타입 힌트](#11-타입-힌트)
12. [보너스 기능](#12-보너스-기능)
13. [구현 순서](#13-구현-순서)
14. [최종 점검](#14-최종-점검)

---

## 1. 목표와 제약

### 학습 목표
- JSONL 파일 저장으로 CRUD, 검색, 요약, 입출력을 구현한다.
- 모델 / 저장소 / 서비스 / CLI 계층의 책임을 나눈다.
- `yield` 제너레이터로 파일을 스트리밍 처리한다.
- 데코레이터로 예외 처리, 로그, 시간 측정을 분리한다.
- 타입 힌트로 입출력 계약을 명확히 한다.

### 제약
- Python 3.10 이상
- **표준 라이브러리만 사용** (`pip install` 금지)
- 최소 3개 이상의 모듈, 최소 2개 이상의 클래스
- 옵션 표기는 `--`로 통일
- 스택트레이스 출력 금지

### 범위 밖
GUI, 웹, DB, 다중 사용자, 여러 프로세스의 동시 실행은 지원하지 않습니다.

---

## 2. 실행 방법

```bash
python -m budget_app <command> [options]
python -m budget_app --help
python -m budget_app <command> --help
```

### 공통 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--help` | - | 사용법 출력 (모든 명령과 하위 명령) |
| `--datadir PATH` | `./data` | 저장 폴더 변경 |
| `--verbose` | 꺼짐 | 실행 시간 출력 |

공통 옵션은 명령어 앞과 뒤 어디에나 쓸 수 있습니다.

---

## 3. 명령어 명세

| 명령 | 입력 방식 | 주요 옵션 |
|---|---|---|
| `add` | 대화형 | - |
| `list` | 옵션 | `--limit N` (기본 10) |
| `search` | 옵션 | `--from` `--to` `--category` `--type` `--q` `--tag` `--limit N` (기본 100) |
| `summary` | 옵션 | `--month YYYY-MM` (필수) `--top N` (기본 3) |
| `budget set` | 옵션 | `--month` `--amount` (둘 다 필수) |
| `budget show` | 옵션 | `--month` (생략 시 전체) |
| `category add` / `remove` | 대화형 | - |
| `category list` | - | - |
| `update` | **옵션 (고정)** | `--id` (필수) `--date` `--type` `--category` `--amount` `--memo` `--tags` |
| `delete` | 옵션 | `--id` (필수) |
| `import` | 옵션 | `--from CSV` (필수) |
| `export` | 옵션 | `--out CSV` (필수), `--month` 또는 `--from` + `--to` |
| `backup` | - | 보너스 |
| `recurring` | 혼합 | 보너스 |

### 3.1 add

```text
$ python -m budget_app add
날짜(YYYY-MM-DD): 2024-01-15
타입(income/expense): expense
카테고리: food
금액(양수): 15000
메모(선택): 점심
태그(쉼표로 구분, 없으면 엔터): meal
[저장 완료] id=TX-000012
```

- 잘못된 값을 입력하면 오류와 힌트를 보여주고 **해당 항목만** 다시 묻습니다.
- 등록되지 않은 카테고리는 목록을 보여주고 `category add`를 안내한 뒤 다시 묻습니다.
- 입력 중 `Ctrl+C` 또는 EOF가 발생하면 저장하지 않고 종료합니다.

### 3.2 list

```bash
python -m budget_app list --limit 3
```

- 최신순(날짜 내림차순, 같은 날짜는 id 내림차순)으로 출력합니다.
- 내역이 없으면 `데이터 없음`을 출력합니다.

### 3.3 search

```bash
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --type expense
python -m budget_app search --category food --q 점심 --tag meal
```

- 여러 조건은 모두 만족해야 합니다(AND).
- `--from`, `--to`는 해당 날짜를 포함합니다. `--from`이 `--to`보다 늦으면 오류입니다.
- `--q`는 메모 부분 일치(대소문자 무시), `--tag`는 태그 정확히 일치입니다.
- 결과는 최신순입니다. `--limit`보다 많으면 전체 건수와 표시 건수를 알려줍니다.

### 3.4 summary와 budget

```text
$ python -m budget_app budget set --month 2024-01 --amount 500000
[저장 완료] 2024-01 예산 500000원

$ python -m budget_app summary --month 2024-01 --top 3
총 수입: 3000000원
총 지출: 215000원
잔액: 2785000원
예산: 500000원 (사용률 43.0%)
지출 TOP 3
1) rent 150000원
2) food 45000원
3) transport 20000원
```

- 사용률 = 월 총지출 ÷ 예산 × 100 (소수 첫째 자리)
- 지출이 예산보다 크면 `[경고] 예산을 N원 초과했습니다.`를 출력합니다.
- 해당 월에 내역이 없으면 `데이터 없음`을 출력합니다. 예산이 있으면 함께 보여줍니다.
- 같은 달에 예산을 다시 설정하면 덮어씁니다.

### 3.5 category

```text
$ python -m budget_app category add
카테고리명: hobby
[저장 완료] category=hobby
```

- 앞뒤 공백을 제거하고 소문자로 저장합니다. 빈 값과 중복은 거부합니다.
- 거래나 반복 규칙에서 사용 중인 카테고리는 **삭제를 막습니다.**

### 3.6 update / delete

```bash
python -m budget_app update --id TX-000012 --amount 18000 --memo "저녁"
python -m budget_app delete --id TX-000012
```

- `update`는 옵션 방식으로 고정합니다. 지정한 필드만 바꾸고 `add`와 같은 검증을 적용합니다.
- `--tags`는 기존 태그 전체를 교체합니다. `--memo=""`, `--tags=""`는 값을 비웁니다.
- 수정할 옵션이 하나도 없으면 사용법 오류입니다.
- 없는 id는 `[오류] 없는 데이터입니다`를 출력하고 파일을 바꾸지 않습니다.

### 3.7 import / export

```bash
python -m budget_app export --out export.csv --month 2024-01
python -m budget_app export --out export.csv --from 2024-01-01 --to 2024-03-31
python -m budget_app import --from import.csv
```

CSV는 UTF-8이어야 합니다. Excel에서는 "CSV UTF-8" 형식으로 저장합니다.

- `export`는 `--month` 또는 `--from` + `--to` 중 하나가 반드시 필요하며, 둘을 섞어 쓸 수 없습니다.
- `export`의 `--out`이 저장 데이터 파일을 가리키면 거부합니다.
- `import`는 잘못된 행을 건너뛰고 행 번호와 이유를 출력합니다.
- 정상 행은 **한 번의 원자적 쓰기**로 모두 반영합니다. 중간에 실패하면 아무것도 반영되지 않습니다.
- 파일이 없거나 헤더가 잘못되면 전체를 중단합니다.
- id는 새로 발급합니다. 같은 파일을 두 번 가져오면 내역이 중복됩니다.

결과 예: `[완료] imported=5, skipped=0`

---

## 4. 데이터 모델과 입력 검증

### Transaction

| 필드 | 타입 | 필수 | 규칙 |
|---|---|---|---|
| `id` | `str` | 자동 | `TX-000001` 형식, 유일, 삭제 후에도 재사용 안 함 |
| `type` | `"income"` / `"expense"` | Y | 두 값만 허용 |
| `date` | `str` | Y | `YYYY-MM-DD`, 실제 존재하는 날짜 |
| `amount` | `int` | Y | 1 이상의 정수 (원) |
| `category` | `str` | Y | 등록된 카테고리 |
| `memo` | `str` | N | 기본 `""` |
| `tags` | `list[str]` | N | 기본 빈 목록 |
| `recurring_id` | `str \| None` | N | 반복 규칙으로 생성한 경우만 |

### 그 밖의 모델
- `Budget`: `month`, `amount`
- `RecurringRule`: `id`, `day`, `type`, `category`, `amount`, `memo`, `tags`

모든 모델은 `dataclass`로 정의합니다. 검증 로직은 `validators.py`에 모아 `add`, `update`, `import`가 함께 사용합니다.

---

## 5. 저장 정책

저장 형식은 **JSONL**(한 줄에 JSON 객체 하나, UTF-8)입니다.

| 파일 (`./data/`) | 내용 | 한 줄 예시 |
|---|---|---|
| `transactions.jsonl` | 거래 | `{"id":"TX-000001","type":"expense","date":"2024-01-15","amount":15000,"category":"food","memo":"점심","tags":["meal"],"recurring_id":null}` |
| `categories.jsonl` | 카테고리 | `{"name":"food"}` |
| `budgets.jsonl` | 월 예산 | `{"month":"2024-01","amount":500000}` |
| `recurring.jsonl` | 반복 규칙 (보너스) | `{"id":"RC-000001","day":25,"type":"income","category":"salary","amount":3000000,"memo":"월급","tags":[]}` |
| `meta.json` | 다음 id 번호 | `{"next_tx":2,"next_rc":2}` |
| `app.log` | 실행 로그 | - |

### 초기 실행
- 폴더와 파일이 없으면 자동으로 생성합니다.
- 카테고리 파일이 비어 있으면 기본 카테고리를 생성합니다: `food`, `transport`, `rent`, `salary`, `etc`

### 데이터 안전 규칙
1. 전체를 다시 쓰는 작업(update, delete, import 등)은 **같은 폴더의 임시 파일에 쓰고 `flush` + `fsync` 후 `os.replace`로 교체**합니다.
2. 실패하면 임시 파일을 지우고 원본을 그대로 둡니다.
3. 손상된 줄을 만나면 파일명과 줄 번호를 알리고 중단합니다. **조용히 건너뛰거나 지우지 않습니다.**
4. id는 `meta.json`을 먼저 갱신한 뒤 거래를 저장합니다. 번호가 건너뛰는 것은 허용하고 중복은 허용하지 않습니다.
5. `meta.json`이 없으면 기존 데이터의 최대 번호로 복구합니다.

---

## 6. CSV 스키마 (import/export)

UTF-8, 헤더 포함, 쉼표 구분입니다.

| column | required | 설명 |
|---|---|---|
| `date` | Y | YYYY-MM-DD |
| `type` | Y | income / expense |
| `category` | Y | 등록된 카테고리 |
| `amount` | Y | 양수 정수 |
| `memo` | N | 문자열 |
| `tags` | N | 쉼표(,) 구분 문자열 |

```csv
date,type,category,amount,memo,tags
2024-01-15,expense,food,15000,점심,"meal,lunch"
```

표준 `csv` 모듈을 사용합니다. 읽을 때는 `utf-8-sig`로 BOM을 허용합니다.

---

## 7. 예외 처리와 종료 코드

```text
[오류] 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).
[힌트] 예: 2024-01-15
```

| 코드 | 의미 |
|---|---|
| `0` | 정상 종료 (`데이터 없음` 포함) |
| `1` | 실행 오류 (없는 id, 사용 중 카테고리, 파일 오류 등) |
| `2` | 명령어/옵션 사용법 오류 |
| `130` | 사용자 중단 (`Ctrl+C`) |

- 모든 오류는 `원인 + 해결 힌트`로 출력하며 스택트레이스를 노출하지 않습니다.
- 도메인 오류는 `AppError(message, hint)`로 정의합니다.
- `argparse`의 기본 오류 메시지도 같은 형식으로 바꿉니다.
- `import`에서 일부 행만 건너뛴 경우는 `0`이며 `skipped` 건수로 알립니다.

---

## 8. 아키텍처

```text
budget_app/
├── __init__.py
├── __main__.py      # 진입점
├── cli.py           # argparse, 대화형 입력, 출력
├── formatter.py     # 테이블 정렬
├── services.py      # BudgetService, CategoryService, TransactionService
├── csv_io.py        # import / export
├── recurring.py     # 반복 내역 (보너스)
├── backup.py        # 백업 (보너스)
├── repositories.py  # TransactionRepository, CategoryStore, BudgetStore, RecurringStore
├── storage.py       # JSONL 스트리밍 읽기, 원자적 쓰기
├── models.py        # dataclass
├── validators.py    # 입력 검증
├── decorators.py    # 예외 처리, 로그, 시간 측정
└── errors.py        # AppError
```

| 계층 | 책임 | 하지 않는 것 |
|---|---|---|
| CLI | 입력 해석, 결과 출력 | 파일 직접 접근 |
| Service | 업무 규칙(예산 계산, 삭제 가능 여부) | `input()` / `print()` |
| Repository | 파일 읽기/쓰기 | 업무 규칙 판단 |
| Model | 데이터 구조 | 입출력 |

의존 방향: `CLI → Service → Repository → Storage`

---

## 9. 스트리밍(제너레이터)

```python
def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)
```

실제 구현에는 손상된 줄의 오류 처리를 추가합니다.

- `read()`, `readlines()`, `list(iter_...)`로 거래 전체를 올리지 않습니다.
- `list` / `search`: 파일은 입력 순서로 저장되므로 `heapq.nlargest(limit, ...)`로 최신 N건만 메모리에 유지합니다.
- `summary`: 한 줄씩 읽으며 합계만 누적합니다.
- `update` / `delete`: 한 줄씩 읽어 임시 파일에 바로 씁니다.
- `export`: 한 줄씩 걸러 CSV에 바로 씁니다. 출력 순서는 저장 순서입니다.

---

## 10. 데코레이터

| 데코레이터 | 역할 |
|---|---|
| `@handle_errors` | 예외를 `[오류]/[힌트]` 메시지와 종료 코드로 변환 |
| `@log_execution` | 명령 이름과 성공/실패를 `app.log`에 기록 |
| `@measure_time` | `--verbose`일 때 실행 시간 출력 |

모든 명령이 거치는 `run_command`에 적용하며 `functools.wraps`를 사용합니다. 로그에는 금액, 메모 같은 거래 내용을 남기지 않습니다. 로그 기록에 실패해도 명령 실행은 계속합니다.

---

## 11. 타입 힌트

- 모든 함수의 매개변수와 반환값에 타입을 표기합니다.
- `TransactionType = Literal["income", "expense"]`
- 스트리밍 함수는 `Iterator[Transaction]`을 반환합니다.
- 없을 수 있는 값은 `X | None`으로 표기합니다.
- 데코레이터는 `ParamSpec`, `TypeVar`로 원래 함수의 시그니처를 보존합니다.

---

## 12. 보너스 기능

### 12.1 백업

```bash
python -m budget_app backup
# [완료] data/backups/backup-20261226-143000.zip
```

- 저장 데이터 파일(`*.jsonl`, `meta.json`)을 `zipfile`로 압축합니다.
- 같은 이름이 있으면 덮어쓰지 않고 번호를 붙입니다.
- 복구: 현재 `data` 폴더를 따로 보관한 뒤 zip 내용을 `data`에 풉니다.

### 12.2 반복 내역

```bash
python -m budget_app recurring add                    # 대화형: 매월 며칠, 타입, 카테고리, 금액, 메모, 태그
python -m budget_app recurring list
python -m budget_app recurring remove --id RC-000001
python -m budget_app recurring generate --month 2024-02
```

- `day`는 1~31입니다. 해당 월에 없는 날짜는 말일로 생성합니다.
- 같은 달에 같은 `recurring_id`의 거래가 있으면 다시 생성하지 않습니다.
- 규칙을 삭제해도 이미 생성한 거래는 남습니다.
- 결과 예: `[완료] generated=2, skipped=0`

### 12.3 테이블 정렬

```text
ID        | 날짜       | 타입    | 카테고리 |  금액 | 메모 | 태그
TX-000012 | 2024-01-15 | expense | food     | 15000 | 점심 | meal
```

- 외부 라이브러리 없이 `formatter.py`에서 처리합니다.
- 한글 폭은 `unicodedata.east_asian_width`로 계산합니다.

### 12.4 저장 원자성
[5. 저장 정책](#5-저장-정책)의 임시 파일 + `os.replace` 방식을 적용합니다.

---

## 13. 구현 순서

한 단계를 끝내고 완료 조건을 확인한 뒤 커밋합니다.

- [x] **1단계. 프로젝트 골격**: 패키지 구조, `argparse`, `--help`, `--datadir`
  - 완료: 모든 명령의 `--help`가 출력된다.
- [x] **2단계. 모델, 검증, 오류**: `models.py`, `validators.py`, `errors.py`
  - 완료: 잘못된 날짜, 금액, 타입이 `AppError`가 된다.
- [x] **3단계. 데코레이터**: 예외 처리, 로그, 시간 측정
  - 완료: 오류 시 스택트레이스 없이 0이 아닌 코드로 종료한다.
- [x] **4단계. 저장 계층**: 스트리밍 읽기, 원자적 쓰기, 초기 파일 생성
  - 완료: 첫 실행에 데이터 파일과 기본 카테고리가 생긴다.
- [x] **5단계. category**: add / list / remove
  - 완료: 중복 추가가 거부된다.
- [x] **6단계. add, list**
  - 완료: 재실행 후에도 데이터가 남고 최신순으로 보인다.
- [x] **7단계. search**
  - 완료: 각 조건과 조합 조건이 동작한다.
- [x] **8단계. update, delete**: 사용 중 카테고리 삭제 차단 확인
  - 완료: 없는 id 요청 시 파일이 바뀌지 않는다.
- [x] **9단계. budget, summary**
  - 완료: 사용률, 초과 경고, `데이터 없음`이 출력된다.
- [x] **10단계. import, export**
  - 완료: 내보낸 CSV를 빈 `--datadir`에 다시 가져올 수 있다. (사용자 카테고리는 먼저 추가)
- [x] **11단계. 보너스**: 테이블 정렬, 백업, 반복 내역, 원자성 점검
  - 완료: 12절의 동작을 모두 확인한다.
- [x] **12단계. 마무리**: README를 실제 구현에 맞게 갱신, 최종 점검

---

## 14. 최종 점검

### 동작
- [ ] 10개 요구 항목(add, list, search, summary, budget, category, update, delete, import/export, 저장·README 조건)이 동작한다.
- [ ] 모든 명령에서 `--help`가 출력된다.
- [ ] 프로그램을 다시 실행해도 데이터가 유지된다.
- [ ] 오류 후 `echo $?` 값이 0이 아니다. (PowerShell: `$LASTEXITCODE`)
- [ ] 어떤 오류에서도 스택트레이스가 나오지 않는다.
- [ ] `--datadir`로 다른 폴더를 사용할 수 있다.
- [ ] 외부 라이브러리 import가 없다.
- [ ] 보너스 4개가 동작한다.

### 설명할 수 있어야 하는 것
- [ ] 파일 기반 CRUD에서 수정/삭제 시 전체를 다시 쓰는 이유
- [ ] 모델, 저장소, 서비스, CLI의 책임
- [ ] `yield`의 동작 방식과 스트리밍의 이점
- [ ] 데코레이터로 공통 관심사를 분리한 이유
- [ ] 타입 힌트로 얻는 이점 (실제 코드 예)