"""explainer-video, vector khoa học rực màu"""
from modules.render.providers._explainer import ExplainerRenderer


class P(ExplainerRenderer):
    id = "explainer_vector"
    name = "explainer-video · vector khoa học rực màu"
    note = "Khối vector phẳng, màu bão hòa, kiểu kênh khoa học vũ trụ"
    style = "kurzgesagt-cosmos"


PROVIDER = P()
