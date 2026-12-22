"""lemo-opuscar, phong cách bản vẽ kỹ thuật: nét trắng xanh trên giấy xanh có lưới ô ly, khung bản vẽ."""
from modules.render.providers._lemo import LemoRenderer


class LemoBlueprint(LemoRenderer):
    id = "lemo_blueprint"
    name = "lemo-opuscar · bản vẽ kỹ thuật"
    note = "Hình minh họa động do Claude vẽ, nét trắng xanh trên giấy xanh có lưới ô ly, khung bản vẽ"
    style = "blueprint"


PROVIDER = LemoBlueprint()
