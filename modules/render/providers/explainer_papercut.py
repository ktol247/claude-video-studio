"""explainer-video, tranh giấy cắt"""
from modules.render.providers._explainer import ExplainerRenderer


class P(ExplainerRenderer):
    id = "explainer_papercut"
    name = "explainer-video · tranh giấy cắt"
    note = "Minh họa sách tranh, lớp giấy cắt, hợp chuyện kể và trí tuệ người xưa"
    style = "teded-editorial-cutout"


PROVIDER = P()
