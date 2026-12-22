"""SQLite: một file studio.db cạnh app."""
import json

from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine, select

from core.config import ROOT

engine = create_engine(
    f"sqlite:///{ROOT / 'studio.db'}",
    connect_args={"check_same_thread": False, "timeout": 30},
)


@sa_event.listens_for(engine, "connect")
def _pragmas(conn, _):
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


def init() -> None:
    from core import models  # noqa: F401  (đăng ký các bảng)

    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    """create_all không thêm cột mới vào bảng đã có: thêm cột thiếu (kèm giá trị mặc định) để studio.db cũ chạy tiếp."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in have:
                    continue
                default = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                ddl = f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col.type.compile(engine.dialect)}'
                if default is not None:
                    ddl += " DEFAULT " + (str(int(default)) if isinstance(default, (bool, int)) else "'" + str(default).replace("'", "''") + "'")
                conn.execute(text(ddl))


def session() -> Session:
    return Session(engine, expire_on_commit=False)


def read_setting(key: str):
    from core.models import Setting

    with session() as s:
        row = s.get(Setting, key)
        return json.loads(row.value_json) if row else None


def write_setting(key: str, value) -> None:
    from core.models import Setting

    with session() as s:
        row = s.get(Setting, key) or Setting(key=key, value_json="null")
        row.value_json = json.dumps(value, ensure_ascii=False)
        s.add(row)
        s.commit()


def all_settings() -> dict:
    from core.models import Setting

    with session() as s:
        return {r.key: json.loads(r.value_json) for r in s.exec(select(Setting))}
