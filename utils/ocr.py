import pytesseract
from .image_processor import preprocess_for_ocr

def extract_title_candidates(img_path: str, topk: int = 3):
    proc = preprocess_for_ocr(img_path)
    text = pytesseract.image_to_string(proc, lang="eng+kor")
    # 간단 후보 추출: 대문자/첫줄/짧은 라인 상위 추정
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    lines.sort(key=lambda x: (-sum(ch.isupper() for ch in x), len(x)))
    return lines[:topk], text
