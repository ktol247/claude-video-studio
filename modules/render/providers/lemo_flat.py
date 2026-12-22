"""lemo-opuscar, phong cách hoạt hình phẳng: khối màu tươi, nét gọn, nền xanh ngọc."""
from modules.render.providers._lemo import LemoRenderer


class LemoFlat(LemoRenderer):
    id = "lemo_flat"
    name = "lemo-opuscar · hoạt hình phẳng"
    note = "Hình minh họa động do Claude vẽ, khối màu phẳng trên thẻ trắng"
    style = "flat"


PROVIDER = LemoFlat()
