"""lemo-opuscar, phong cách tranh khắc giấy cổ: mực nâu đen trên giấy cổ, tô khối sáng tối, nét khắc ở phía tối, khung bản in hai nét."""
from modules.render.providers._lemo import LemoRenderer


class LemoEngraving(LemoRenderer):
    id = "lemo_engraving"
    name = "lemo-opuscar · tranh khắc giấy cổ"
    note = "Hình minh họa động do Claude vẽ, mực nâu đen trên giấy cổ, tô khối sáng tối, nét khắc ở phía tối, khung bản in hai nét"
    style = "engraving"


PROVIDER = LemoEngraving()
