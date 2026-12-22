"""explainer-video, cắt lớp máy móc 3D"""
from modules.render.providers._explainer import ExplainerRenderer


class P(ExplainerRenderer):
    id = "explainer_cutaway"
    name = "explainer-video · cắt lớp máy móc 3D"
    note = "Mô hình 3D, cắt lớp để thấy bộ phận chuyển động bên trong"
    style = "machine-cutaway-3d"


PROVIDER = P()
