"""把演示库重置成 40 道数学/英语错题，并用程序渲染的题目图片替代网络图。

流程：备份 → 清空错题与试卷 → 渲染 40 张图 → 入库 → 清理不再引用的图片 → 打印统计。

用法（在 backend 目录下）：

    uv run python scripts/reset_questions.py
    uv run python scripts/reset_questions.py --dry-run   # 只出图和报告，不写库
"""

import argparse
import random
import shutil
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from question_bank import QUESTION_BANK
from render_question_image import render_question_image, text_width
from sqlalchemy import delete, func, select

from app.db import Base, make_engine, make_session_factory
from app.db_version import ensure_latest
from app.models import Mistake, Paper, PaperItem, Subject, Tag, mistake_tag
from app.services.subjects import SubjectService

SEED = 20261211
# 40 道题的录入时间偏移（天），分组成簇，让趋势图有起伏而不是一条平线
DAY_OFFSETS = [
    0, 1, 1, 2, 3,
    6, 7, 9, 10,
    14, 15, 17, 20,
    25, 27, 29, 31, 33,
    38, 41, 44, 47, 50,
    55, 58, 61, 64, 66,
    70, 73, 76, 79, 82,
    88, 92, 96, 100, 104, 112, 119,
]  # fmt: skip


def backup(data_dir: Path) -> Path:
    """把数据库与全部图片复制到 data/backup-时间戳，返回备份目录。

    参数：data_dir 为数据目录（含 mistakes.db 与 images/）。
    返回：备份目录路径。
    失败行为：源文件不存在时由 shutil 抛 FileNotFoundError。
    """
    stamp = datetime.now(UTC).astimezone().strftime("%Y%m%d-%H%M%S")
    target = data_dir / f"backup-{stamp}"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(data_dir / "mistakes.db", target / "mistakes.db")
    images = data_dir / "images"
    if images.is_dir():
        shutil.copytree(images, target / "images")
    return target


def clear_all(session) -> None:
    """清空试卷、错题与标签；先删关联行，避免依赖外键级联。"""
    session.execute(delete(PaperItem))
    session.execute(delete(Paper))
    session.execute(delete(mistake_tag))
    session.execute(delete(Mistake))
    session.execute(delete(Tag))
    session.commit()


def mastery_for(offset_days: int, rng: random.Random) -> int:
    """按“录入越久越可能掌握”给出 1~5 级，并加一次小幅扰动。

    参数：offset_days 距今天数，rng 固定种子的随机源。
    返回：1~5 的掌握等级。
    """
    if offset_days >= 95:
        level = 5
    elif offset_days >= 72:
        level = 4
    elif offset_days >= 45:
        level = 3
    elif offset_days >= 22:
        level = 2
    else:
        level = 1
    if rng.random() < 0.45:
        level += rng.choice([-1, 1])
    return max(1, min(5, level))


def render_images(images_dir: Path) -> list[str]:
    """把题库里的每道题渲染成一张图片，返回与题库顺序一致的 image_id 列表。

    参数：images_dir 输出目录，不存在时自动创建。
    返回：32 位十六进制的图片编号列表。
    """
    images_dir.mkdir(parents=True, exist_ok=True)
    image_ids: list[str] = []
    for index, item in enumerate(QUESTION_BANK, start=1):
        image_id = uuid.uuid4().hex
        render_question_image(
            item["content"],
            item["subject"],
            index,
            images_dir / f"{image_id}.jpg",
            seed=SEED + index,
        )
        image_ids.append(image_id)
    return image_ids


def report_wrapped_lines() -> list[int]:
    """找出选项行过宽、会被自动折行的英文题号。

    中文题干和英文题干换行属于正常排版；只有 A./B./C./D. 选项行被拆开才不好看。
    """
    wrapped: list[int] = []
    for index, item in enumerate(QUESTION_BANK, start=1):
        if item["subject"] != "英语":
            continue
        for line in item["content"].split("\n"):
            if line.strip().startswith(("A.", "B.", "C.", "D.")) and text_width(line) > 860:
                wrapped.append(index)
                break
    return wrapped


def insert_mistakes(session, data_dir: Path, image_ids: list[str]) -> None:
    """按题库写入 40 道错题，并分配时间、掌握等级、难度与知识点标签。

    参数：session 数据库会话，data_dir 数据目录，image_ids 与题库顺序一致的图片编号。
    """
    rng = random.Random(SEED)
    now = datetime.now(UTC).replace(microsecond=0)
    offsets = list(DAY_OFFSETS)
    rng.shuffle(offsets)

    subjects = {s.name: s for s in session.scalars(select(Subject)).all()}
    tag_cache: dict[str, Tag] = {}

    rows = []
    for item, image_id, offset in zip(QUESTION_BANK, image_ids, offsets, strict=True):
        subject = subjects.get(item["subject"])
        if subject is None:
            subject = Subject(name=item["subject"])
            session.add(subject)
            session.flush()
            subjects[item["subject"]] = subject

        created = now - timedelta(days=offset, hours=rng.randint(0, 12))
        level = mastery_for(offset, rng)
        tags = []
        for name in item["tags"]:
            tag = tag_cache.get(name)
            if tag is None:
                tag = Tag(name=name)
                session.add(tag)
                session.flush()
                tag_cache[name] = tag
            tags.append(tag)

        mistake = Mistake(
            content=item["content"],
            answer=item["answer"],
            error_reason=item["error_reason"],
            subject_id=subject.id,
            image_id=image_id,
            difficulty=item["difficulty"],
            mastery_level=level,
            mastered_at=created + timedelta(days=rng.randint(1, 5)) if level >= 4 else None,
            created_at=created,
            updated_at=created,
        )
        mistake.tags = tags
        rows.append(mistake)

    rows.sort(key=lambda row: row.created_at)
    session.add_all(rows)
    session.commit()


def drop_unused_images(data_dir: Path, keep: set[str]) -> int:
    """删除 images 目录里不再被引用的图片文件，返回删除数量。"""
    removed = 0
    for path in (data_dir / "images").glob("*"):
        if path.is_file() and path.stem not in keep:
            path.unlink()
            removed += 1
    return removed


def main() -> None:
    """命令行入口：备份、清库、出图、入库并打印统计。"""
    parser = argparse.ArgumentParser(description="重置演示库为 40 道数学/英语错题")
    parser.add_argument("--data-dir", default="data", help="数据目录（默认 backend/data）")
    parser.add_argument("--dry-run", action="store_true", help="只渲染图片并报告，不写库")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    engine = make_engine(data_dir)
    Base.metadata.create_all(engine)
    ensure_latest(engine)
    session_factory = make_session_factory(engine)

    wrapped = report_wrapped_lines()
    if wrapped:
        print(f"警告：以下题号发生自动折行，建议调整换行：{wrapped}")

    if args.dry_run:
        with session_factory() as session:
            SubjectService(session).seed_defaults()
        preview = data_dir / "_dryrun_images"
        image_ids = render_images(preview)
        print(
            f"dry-run：已渲染 {len(image_ids)} 张图到 {preview.resolve()}，未改动数据库与正式图片"
        )
        return

    saved = backup(data_dir)
    with session_factory() as session:
        SubjectService(session).seed_defaults()
        clear_all(session)
        image_ids = render_images(data_dir / "images")
        insert_mistakes(session, data_dir, image_ids)

    removed = drop_unused_images(data_dir, set(image_ids))

    with session_factory() as session:
        total = session.scalar(select(func.count()).select_from(Mistake)) or 0
        by_subject = dict(
            session.execute(
                select(Subject.name, func.count())
                .join(Mistake, Mistake.subject_id == Subject.id)
                .group_by(Subject.name)
            ).all()
        )
        by_difficulty = dict(
            session.execute(
                select(Mistake.difficulty, func.count()).group_by(Mistake.difficulty)
            ).all()
        )
        by_level = dict(
            session.execute(
                select(Mistake.mastery_level, func.count()).group_by(Mistake.mastery_level)
            ).all()
        )
        oldest = session.scalar(select(func.min(Mistake.created_at)))
        newest = session.scalar(select(func.max(Mistake.created_at)))
        tags = session.scalar(select(func.count()).select_from(Tag)) or 0
        missing_images = [
            mistake_id
            for mistake_id, image_id in session.execute(select(Mistake.id, Mistake.image_id)).all()
            if image_id is None or not (data_dir / "images" / f"{image_id}.jpg").exists()
        ]

    print(f"备份目录：{saved.resolve()}")
    print(f"题数：{total}；学科：{by_subject}")
    print(f"难度：{sorted(by_difficulty.items())}；掌握等级：{sorted(by_level.items())}")
    print(f"标签数：{tags}；时间范围：{oldest} ~ {newest}")
    print(f"新图片 {len(image_ids)} 张，删除旧图片 {removed} 个文件，缺图 {len(missing_images)} 条")


if __name__ == "__main__":
    main()
