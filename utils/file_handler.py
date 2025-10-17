import base64
from PyQt5.QtWidgets import QFileDialog

def get_image_file(parent=None):
    path, _ = QFileDialog.getOpenFileName(
        parent, "이미지 선택", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)"
    )
    return path

def encode_image_to_base64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")
