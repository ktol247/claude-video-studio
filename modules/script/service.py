"""M2 Kịch bản: nghe 'episode.created' (qua pipeline) → viết kịch bản → phát 'script.ready'."""
import json

from sqlmodel import select

from core import config, events, jobs, registry
from core.db import session
from core.models import Episode, Idea, now
from modules.script.base import normalize


def _save(ep: Episode, script: dict, status: str | None = None) -> None:
    folder = config.EPISODES / ep.dir
    (folder / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    with session() as s:
        row = s.get(Episode, ep.id)
        row.script_json = json.dumps(script, ensure_ascii=False)
        if script.get("title"):
            row.title = script["title"]
        if status:
            row.status, row.error = status, ""
        row.updated_at = now()
        s.add(row)
        s.commit()


def _series_context(ep: Episode, idea: Idea) -> tuple[str, list[str], str]:
    """Tiêu đề tập ngay trước (bỏ tập đã hủy), các ý tưởng chưa làm, và ý tưởng của tập đã tạo sẽ lên sóng ngay sau
    (tập kế tiếp theo số thứ tự, chưa đăng): để kịch bản nối tập và giới thiệu tập sau cho đúng."""
    with session() as s:
        prev = s.exec(select(Episode).where(Episode.id < ep.id, Episode.status != "loi").order_by(Episode.id.desc())).first()
        ideas = s.exec(select(Idea).where(Idea.status == "chua_lam", Idea.id != idea.id).order_by(Idea.id)).all()
        nxt = s.exec(select(Episode).where(Episode.id > ep.id, Episode.status.not_in(["loi", "da_dang", "da_hen_gio"]))
                     .order_by(Episode.id)).first()
        following = s.get(Idea, nxt.idea_id).title if nxt and nxt.idea_id else ""
    return (prev.title if prev else ""), [i.title for i in ideas], following


NEXT_NOTE = "Đã hẹn ở cuối tập {n}: làm tiếp ngay sau tập đó"


def _mark_next(ep: Episode, next_title: str) -> None:
    """Ghi chú lên ý tưởng được hẹn, để nhớ làm nó ngay sau tập này."""
    if not next_title:
        return
    with session() as s:
        idea = s.exec(select(Idea).where(Idea.title == next_title)).first()
        if idea:
            note = NEXT_NOTE.format(n=ep.id)
            idea.note = note if not idea.note else (idea.note if note in idea.note else idea.note + "\n" + note)
            s.add(idea)
            s.commit()


@jobs.handler("script")
def write_script(job_id, episode_id, progress):
    with session() as s:
        ep = s.get(Episode, episode_id)
        idea = s.get(Idea, ep.idea_id)
        ep.status, ep.error, ep.updated_at = "viet_kich_ban", "", now()
        s.add(ep)
        s.commit()
    prev, upcoming, following = _series_context(ep, idea)
    if ep.choices.get("redo"):           # làm lại tập cũ: chỉ được hẹn tập liền sau trong nhóm, và chỉ khi nối tiếp trực tiếp
        from modules.publish.redo import following_idea
        nxt = following_idea(ep)
        upcoming, following = ([nxt] if nxt else []), ""
    writer = registry.for_episode("script", ep)
    progress(10, f"{writer.name} đang viết…")
    style = ((config.get("script.ideas") or {}).get(idea.id)          # một ý tưởng làm theo khuôn riêng
             or (config.get("script.groups") or {}).get(idea.group) or {})   # nhóm làm theo khuôn riêng (vd. chuyên sâu, dài hơn)
    seconds = int(style.get("seconds") or config.get("script.seconds", 45))
    raw = writer.write(idea.title, idea.group, seconds, config.EPISODES / ep.dir,
                       prev=prev, upcoming=upcoming, following=following, template=style.get("template", ""))
    script = normalize(raw, fallback_title=idea.title)
    if script["next"] not in upcoming + [following]:   # chỉ giữ lời hẹn trỏ tới một ý tưởng có thật, chưa làm
        script["next"] = ""
    _save(ep, script, status="duyet_kich_ban")
    _mark_next(ep, script["next"])
    progress(100, f"Xong: {len(script['scenes'])} cảnh")
    events.emit("script.ready", ep.id)


def update_from_form(episode_id: int, form) -> dict:
    """Lưu kịch bản bạn sửa trong app."""
    with session() as s:
        ep = s.get(Episode, episode_id)
    old = ep.script
    scenes = []
    n = int(form.get("count", 0))
    for i in range(n):
        if form.get(f"del_{i}"):
            continue
        scenes.append({
            "voice": form.get(f"voice_{i}", ""), "screen": form.get(f"screen_{i}", ""),
            "visual": form.get(f"visual_{i}", ""),
        })
    if form.get("add_scene"):
        scenes.append({"voice": "Lời đọc mới.", "screen": "", "visual": ""})
    sources = []
    for line in str(form.get("sources", "")).splitlines():
        if line.strip():
            title, _, url = line.partition("|")
            sources.append({"title": title.strip(), "url": url.strip()})
    script = normalize({
        "title": form.get("title") or old.get("title"), "scenes": scenes,
        "sources": sources, "safety": form.get("safety", ""), "next": old.get("next", ""),
        "comment": form.get("comment", old.get("comment", "")),
    })
    _save(ep, script)
    return script
