from PyQt5.QtWidgets import (
    QMainWindow, QPushButton, QTextEdit, QVBoxLayout, QMessageBox,
    QWidget, QLabel, QHBoxLayout
)
from PyQt5.QtGui import QPixmap
    # noqa
from PyQt5.QtCore import Qt
from utils.file_handler import get_image_file
from utils.config import DB_PATH
from utils.ocr import extract_title_candidates
from api.openai_api import (
    vision_identify,
    gpt_rules_summary,
    vision_title_and_card,
    recommend_similar_games,
)

from api.bgg_api import search_candidates, get_game_meta
from db.storage import init_schema, upsert_game
import sqlite3
import json
def to_plain(text: str) -> str:
    """간단한 마크다운/코드블록 제거 및 줄바꿈 정리."""
    if not isinstance(text, str):
        return ""
    t = text
    for token in ("```json", "```", "**", "__"):
        t = t.replace(token, "")
    t = t.replace("###", "").replace("##", "").replace("#", "")
    t = t.replace("\r\n", "\n").replace("\\n", "\n")
    t = t.replace("\n* ", "\n- ").replace("\n• ", "\n- ")
    return t.strip()
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BoardGame QuickInfo (MVP)")
        self.setGeometry(100, 100, 900, 650)
        self.image_path = None
        self.init_ui()
        self.init_db()

    def init_ui(self):
        self.image_label = QLabel("이미지를 불러오세요")
        self.image_label.setFixedSize(360, 360)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("border: 1px solid #888;")

        self.load_button = QPushButton("이미지 열기")
        self.load_button.clicked.connect(self.load_image)

        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("추가 힌트(시리즈명, 에디션 등) — 비워도 됩니다")

        self.generate_button = QPushButton("식별 + 메타데이터 요약")
        self.generate_button.clicked.connect(self.run_pipeline)

        self.result_output = QTextEdit()
        self.result_output.setReadOnly(True)

        top_left = QVBoxLayout()
        top_left.addWidget(self.image_label)
        top_left.addWidget(self.load_button)

        top_right = QVBoxLayout()
        top_right.addWidget(QLabel("힌트"))
        top_right.addWidget(self.text_input)
        top_right.addWidget(self.generate_button)

        top = QHBoxLayout()
        top.addLayout(top_left)
        top.addLayout(top_right)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(QLabel("결과"))
        layout.addWidget(self.result_output)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

    def init_db(self):
        init_schema()
        # 기존 image_logs 테이블과 호환 유지
        with sqlite3.connect(DB_PATH) as conn:
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS image_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    image BLOB,
                    prompt TEXT,
                    response TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def load_image(self):
        try:
            path = get_image_file(self)
            if path:
                pixmap = QPixmap(path).scaled(
                    self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio
                )
                if pixmap.isNull():
                    raise ValueError("이미지를 불러올 수 없습니다.")
                self.image_label.setPixmap(pixmap)
                self.image_path = path
        except Exception as e:
            QMessageBox.warning(self, "오류", f"이미지 불러오기 실패: {e}")

    def run_pipeline(self):
        if not self.image_path:
            self.result_output.setPlainText("이미지를 먼저 불러와 주세요.")
            return

        try:
            hint = self.text_input.toPlainText().strip()

            # ---------- 1) OCR 시도 (실패해도 계속 진행) ----------
            try:
                ocr_candidates, raw_ocr = extract_title_candidates(self.image_path)
            except Exception:
                ocr_candidates, raw_ocr = [], ""

            # ---------- 2) GPT 비전 단서 ----------
            raw_vision = vision_identify(self.image_path, hint)
            try:
                vision_json = json.loads(raw_vision)
                vision_title = vision_json.get("title") or ""
                alt_names = vision_json.get("alt_names", [])
                keywords = vision_json.get("keywords", [])
            except Exception:
                vision_title, alt_names, keywords = "", [], []

            # ---------- 3) BGG 검색 (비전/ocr/힌트 모두 활용) ----------
            queries = []
            queries += [vision_title] if vision_title else []
            queries += alt_names
            queries += ocr_candidates
            if hint:
                queries.append(hint)

            # 공백/중복 제거
            qnorm, seen = [], set()
            for q in queries:
                qq = (q or "").strip()
                if not qq:
                    continue
                low = qq.lower()
                if low in seen:
                    continue
                seen.add(low)
                qnorm.append(qq)

            meta = None
            last_candidates = []

            for q in qnorm:
                cand = search_candidates(q, limit=7)
                last_candidates.extend(cand)
                if not cand:
                    continue
                picked = next((c for c in cand if c["name"].lower() == q.lower()), cand[0])
                meta = get_game_meta(picked["id"])
                if meta and meta.get("title"):
                    break

            # ---------- 4) 결과 만들기 ----------
            if meta:
                # BGG 성공: 자세한 카드 + 유사 게임
                card = gpt_rules_summary(meta, verbose=True)
                recs = recommend_similar_games(meta)

                title_line = meta.get('title') or "(제목 확인 불가)"
                clean_card = to_plain(card)
                clean_recs = to_plain(recs)

                pretty = (
                    f"{title_line}\n\n"
                    f"{clean_card}\n\n"
                    f"[비슷한 게임]\n{clean_recs}"
                )
                self.result_output.setPlainText(pretty)

                # DB 저장
                upsert_game(meta)
                with sqlite3.connect(DB_PATH) as conn:
                    c = conn.cursor()
                    with open(self.image_path, "rb") as f:
                        blob = f.read()
                    c.execute("""
                        INSERT INTO image_logs(image, prompt, response) VALUES(?,?,?)
                    """, (blob, hint, pretty))
                    conn.commit()
                return

            # ---------- 5) BGG 실패: 비전 → BGG 재시도 → 그래도 실패면 비전 카드 ----------
            v = vision_title_and_card(self.image_path, verbose=True)

            guess_title = (v.get("title") or "").strip()
            conf = float(v.get("confidence", 0.0))

            meta_by_guess = None
            if guess_title:
                cand2 = search_candidates(guess_title, limit=7)
                if cand2:
                    picked2 = next((c for c in cand2 if c["name"].lower() == guess_title.lower()), cand2[0])
                    meta_by_guess = get_game_meta(picked2["id"])

            if meta_by_guess:  # 비전 추정 제목으로 BGG 매칭 성공
                card = gpt_rules_summary(meta_by_guess, verbose=True)
                recs = recommend_similar_games(meta_by_guess)
                title_line = meta_by_guess.get('title') or guess_title or "(제목 확인 불가)"
                pretty = (
                    f"{title_line} (신뢰도 {conf:.2f})\n\n"
                    f"{to_plain(card)}\n\n"
                    f"[비슷한 게임]\n{to_plain(recs)}"
                )
                self.result_output.setPlainText(pretty)
                # 저장
                upsert_game(meta_by_guess)
                with sqlite3.connect(DB_PATH) as conn:
                    c = conn.cursor()
                    with open(self.image_path, "rb") as f:
                        blob = f.read()
                    c.execute("""INSERT INTO image_logs(image, prompt, response) VALUES(?,?,?)""",
                            (blob, hint, pretty))
                    conn.commit()
                return

            # 최종 백업: 비전 카드(마크다운/코드블록 제거)
            raw_card = v.get("card", "")
            pretty = f"{guess_title or '(제목 미확인)'} (신뢰도 {conf:.2f})\n\n{to_plain(raw_card)}"
            self.result_output.setPlainText(pretty)

            # 저장(선택)
            try:
                with sqlite3.connect(DB_PATH) as conn:
                    c = conn.cursor()
                    with open(self.image_path, "rb") as f:
                        blob = f.read()
                    c.execute("""INSERT INTO image_logs(image, prompt, response) VALUES(?,?,?)""",
                            (blob, hint, pretty))
                    conn.commit()
            except Exception:
                pass

        except Exception as e:
            # ✅ 바깥 try에 대한 except (문법 오류 원인 해결)
            self.result_output.setPlainText(f"오류: {e}")
