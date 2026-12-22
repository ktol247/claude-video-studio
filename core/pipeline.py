"""Điều phối: nối sự kiện với việc cần chạy, theo mục `pipeline` trong config.yaml."""
from core import config, events, jobs


def wire() -> None:
    for event_name, job_kind in (config.CONFIG.get("pipeline") or {}).items():

        def start(episode_id, _kind=job_kind, **_):
            jobs.enqueue(_kind, episode_id)

        events.on(event_name)(start)
