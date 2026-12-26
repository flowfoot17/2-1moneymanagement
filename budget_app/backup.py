"""저장 데이터를 zip 파일 하나로 백업한다."""
import os
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from budget_app.storage import DATA_FILES


def create_backup(datadir: Path) -> Path:
    folder = datadir / "backups"
    folder.mkdir(parents=True, exist_ok=True)

    stem = f"backup-{datetime.now():%Y%m%d-%H%M%S}"
    target = folder / f"{stem}.zip"
    number = 1
    while target.exists():  # 같은 초에 만든 백업을 덮어쓰지 않는다.
        target = folder / f"{stem}-{number}.zip"
        number += 1

    fd, temp_name = tempfile.mkstemp(dir=folder, suffix=".tmp")
    os.close(fd)
    temp = Path(temp_name)
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in (*DATA_FILES, "meta.json"):
                archive.write(datadir / name, arcname=name)
        os.replace(temp, target)  # 완성된 파일만 백업으로 남긴다.
    finally:
        temp.unlink(missing_ok=True)
    return target