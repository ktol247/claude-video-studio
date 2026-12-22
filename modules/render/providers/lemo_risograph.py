"""lemo-opuscar, phong cách in risograph: mực xanh, hồng, vàng trên giấy kem, lưới chấm in, bóng lệch màu."""
from modules.render.providers._lemo import LemoRenderer


class LemoRisograph(LemoRenderer):
    id = "lemo_risograph"
    name = "lemo-opuscar · in risograph"
    note = "Hình minh họa động do Claude vẽ, mực xanh, hồng, vàng trên giấy kem, lưới chấm in, bóng lệch màu"
    style = "risograph"


PROVIDER = LemoRisograph()
