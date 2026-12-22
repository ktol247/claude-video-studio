"""explainer-video, kiến trúc cổ 3D"""
from modules.render.providers._explainer import ExplainerRenderer


class P(ExplainerRenderer):
    id = "explainer_heritage"
    name = "explainer-video · kiến trúc cổ 3D"
    note = "Dạo 3D qua công trình cổ: mái ngói, vòm, tường thành"
    style = "heritage-architecture-walk"


PROVIDER = P()
