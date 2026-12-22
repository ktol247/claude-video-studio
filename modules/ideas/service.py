"""M1 Ý tưởng: kho ý tưởng, chọn ý tưởng để tạo video."""
import json
import logging

from sqlmodel import select

from core import config, events, registry
from core.db import session
from core.models import Episode, Idea, Post, now
from core.util import slug


def add(lines: str, group: str = "", source: str = "nhập tay") -> int:
    """Thêm một hoặc nhiều ý tưởng (mỗi dòng một ý tưởng). Bỏ qua dòng trùng với ý tưởng đã có."""
    titles = [ln.strip(" -*\t") for ln in lines.splitlines()]
    titles = [t for t in titles if t]
    with session() as s:
        existing = {i.title.lower() for i in s.exec(select(Idea))}
        added = 0
        for t in titles:
            if t.lower() in existing:
                continue
            s.add(Idea(title=t, group=group, source=source))
            existing.add(t.lower())
            added += 1
        s.commit()
    return added


def import_from(provider_id: str) -> int:
    """Lấy ý tưởng từ một nguồn (nhà cung cấp trong providers/)."""
    src = registry.chosen("ideas", provider_id)
    added = 0
    for item in src.fetch():
        added += add(item["title"], item.get("group", ""), source=src.name)
    return added


def listing(status: str = "", group: str = "", q: str = "") -> list[dict]:
    with session() as s:
        stmt = select(Idea).order_by(Idea.status != "chua_lam", Idea.id)
        ideas = list(s.exec(stmt))
        posted = {}
        for post, ep in s.exec(select(Post, Episode).where(Post.episode_id == Episode.id, Post.status == "da_dang")):
            posted[ep.idea_id] = post
        active = {}
        for ep in s.exec(select(Episode).order_by(Episode.id)):
            active[ep.idea_id] = ep
    rows = []
    for i in ideas:
        if status and i.status != status:
            continue
        if group and i.group != group:
            continue
        if q and q.lower() not in i.title.lower():
            continue
        rows.append({"idea": i, "post": posted.get(i.id), "episode": active.get(i.id)})
    return rows


def counts() -> dict:
    with session() as s:
        ideas = list(s.exec(select(Idea)))
    out = {"": len(ideas)}
    for i in ideas:
        out[i.status] = out.get(i.status, 0) + 1
    return out


def delete(idea_id: int) -> None:
    with session() as s:
        idea = s.get(Idea, idea_id)
        has_ep = s.exec(select(Episode).where(Episode.idea_id == idea_id)).first()
        if idea and not has_ep:
            s.delete(idea)
            s.commit()


def create_episodes(idea_ids: list[int], choices: dict) -> list[int]:
    """Tạo một tập cho mỗi ý tưởng đã chọn, kèm lựa chọn công cụ riêng của đợt này, rồi phát 'episode.created'."""
    choices = {k: v for k, v in choices.items() if v}
    created = []
    with session() as s:
        for iid in idea_ids:
            idea = s.get(Idea, iid)
            if not idea:
                continue
            ep = Episode(idea_id=idea.id, title=idea.title, choices_json=json.dumps(choices, ensure_ascii=False))
            s.add(ep)
            s.flush()
            ep.dir = f"{ep.id:03d}-{slug(idea.title)}"
            (config.EPISODES / ep.dir).mkdir(parents=True, exist_ok=True)
            idea.status = "dang_lam"
            ep.updated_at = now()
            s.add_all([ep, idea])
            created.append(ep.id)
        s.commit()
    for eid in created:
        events.emit("episode.created", eid)
    return created


def seed_if_empty() -> None:
    """Lần chạy đầu: nhập sẵn các ý tưởng trong ideas.md."""
    with session() as s:
        if s.exec(select(Idea)).first():
            return
    try:
        import_from("markdown")
    except Exception as e:  # noqa: BLE001  (không nhập được thì app vẫn chạy, nhưng báo lại)
        logging.getLogger("ideas").warning("Không nhập được ý tưởng từ ideas.md: %s", e)
