import cv2
import numpy as np

def preprocess_for_ocr(img_path: str) -> "np.ndarray":
    img = cv2.imread(img_path)
    if img is None:
        raise ValueError("이미지 로드 실패")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # 대비 강화
    gray = cv2.equalizeHist(gray)
    # 이진화
    thr = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU | cv2.THRESH_BINARY)[1]
    # 잡음 제거
    thr = cv2.medianBlur(thr, 3)
    return thr
