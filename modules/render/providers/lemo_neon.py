"""lemo-opuscar, phong cách đèn neon: nét phát sáng xanh argon và hồng trên tường gạch tối."""
from modules.render.providers._lemo import LemoRenderer


class LemoNeon(LemoRenderer):
    id = "lemo_neon"
    name = "lemo-opuscar · đèn neon"
    note = "Hình minh họa động do Claude vẽ, nét phát sáng xanh argon và hồng trên tường gạch tối"
    style = "neon"


PROVIDER = LemoNeon()
