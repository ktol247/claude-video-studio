"""lemo-opuscar, phong cách bảng phấn: phấn trắng, cam, vàng trên bảng đá xanh đen, nét phấn rỗ."""
from modules.render.providers._lemo import LemoRenderer


class LemoChalkboard(LemoRenderer):
    id = "lemo_chalkboard"
    name = "lemo-opuscar · bảng phấn"
    note = "Hình minh họa động do Claude vẽ, phấn trắng, cam, vàng trên bảng đá xanh đen, nét phấn rỗ"
    style = "chalkboard"


PROVIDER = LemoChalkboard()
