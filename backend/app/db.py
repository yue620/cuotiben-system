from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import DateTime, Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    """全部 ORM 模型的声明式基类；继承它的类会被登记到同一份 metadata，供建表使用。"""


class UtcDateTime(TypeDecorator):
    """SQLite 不保存时区。存库前统一转成 UTC，读出时补回 UTC 时区，保证接口输出带 Z。"""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        """写入前把带时区的时间转成无时区的 UTC；naive datetime 视为调用方错误并抛 ValueError。"""
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("时间必须带时区，不接受 naive datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        """读出时给 SQLite 的无时区时间补回 UTC；空值原样返回 None。"""
        return None if value is None else value.replace(tzinfo=UTC)


def make_engine(data_dir: Path) -> Engine:
    """确保数据目录存在并创建 SQLite 引擎；每个连接自动开启外键检查。"""
    data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{data_dir / 'mistakes.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _record) -> None:
        """连接建立时执行 PRAGMA，打开 SQLite 默认关闭的外键约束。"""
        # SQLite 默认不检查外键，必须逐连接开启
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    return engine


def make_session_factory(engine: Engine) -> sessionmaker:
    """基于引擎创建 Session 工厂；commit 后不过期对象，便于直接读取刚写入的属性。"""
    return sessionmaker(bind=engine, expire_on_commit=False)
