"""explainer-video, Claude tự chọn phong cách"""
from modules.render.providers._explainer import ExplainerRenderer


class P(ExplainerRenderer):
    id = "explainer_auto"
    name = "explainer-video · Claude tự chọn phong cách"
    note = "Claude chọn 1 trong 132 phong cách theo chủ đề tập, rồi dựng cả video bằng Three.js/Canvas"
    style = "auto"


PROVIDER = P()
