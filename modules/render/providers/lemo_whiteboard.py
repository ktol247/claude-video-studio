"""lemo-opuscar, phong cách bảng trắng: nét bút dạ vẽ dần trên bảng trắng bóng."""
from modules.render.providers._lemo import LemoRenderer


class LemoWhiteboard(LemoRenderer):
    id = "lemo_whiteboard"
    name = "lemo-opuscar · bảng trắng"
    note = "Hình minh họa động do Claude vẽ, nét bút dạ trên bảng trắng"
    style = "whiteboard"


PROVIDER = LemoWhiteboard()
