import base64
from openai import OpenAI
from utils.config import OPENAI_API_KEY

client = OpenAI(api_key=OPENAI_API_KEY)

def vision_identify(image_path: str, extra_prompt: str = "") -> str:
    """
    표지에서 제목/시리즈/고유단서를 뽑아 게임 후보를 좁히기 위한 비전 분석.
    """
    with open(image_path, "rb") as f:
        base64_image = base64.b64encode(f.read()).decode("utf-8")

    prompt = (
        "You're a board game cover expert. From the cover image, extract:\n"
        "- Primary title (original language if visible)\n"
        "- Alternative/series names\n"
        "- Distinctive keywords (publisher logo, edition, icons)\n"
        "- Language on box\n"
        f"- Extra hint: {extra_prompt}\n"
        "Return a concise JSON with fields: title, alt_names[], keywords[], language."
    )

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
            ]
        }],
        max_tokens=400
    )
    return resp.choices[0].message.content

def gpt_rules_summary(meta: dict, verbose: bool = True) -> str:
    sys_prompt = "You are a concise board game docent. Summarize in Korean."
    detail_part = (
        "가능하면 구체적 예시(턴 흐름, 거래 사례 등)도 2~3문장으로 추가하고, "
        "초보 팁 1줄을 마지막에 덧붙여줘."
        if verbose else
        "간결하게 핵심만 요약해줘."
    )
    user_prompt = (
        "아래 보드게임 메타데이터를 바탕으로 카드형 요약을 만들어줘.\n"
        "필수 항목:\n"
        "1) 장르/메커닉(키워드 3~6개)\n"
        "2) 난이도(상/중/하)\n"
        "3) 인원/플레이타임/연령\n"
        "4) 추천 포인트(1~2줄)\n"
        "5) 3~5줄 룰 요약\n"
        "6) 시작 세팅/승리 조건(불릿 3~5개)\n"
        f"{detail_part}\n\n"
        f"메타데이터:\n{meta}"
    )
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": sys_prompt},
                  {"role": "user", "content": user_prompt}],
        max_tokens=700 if verbose else 450,
        temperature=0.3
    )
    return resp.choices[0].message.content

def vision_title_and_card(image_path: str, verbose: bool = True) -> dict:
    import base64, json
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    sys_prompt = "You are an expert at identifying board games from box covers."
    detail_part = (
        "메타데이터가 없더라도 표지에서 유추 가능한 정보와 보편적 상식을 적극 활용해 "
        "규칙 핵심/턴 흐름/추천 포인트를 충분히 자세히 설명해줘. "
        "초보를 위한 시작 팁 1줄도 추가해줘."
        if verbose else
        "과장/추측은 피하고 간결하게 핵심만."
    )
    user_prompt = (
        "보드게임 '표지' 이미지를 보고 제목(원제/국문)을 추정하고 신뢰도(0~1)를 함께 제공.\n"
        "BGG 없이도 카드형 요약을 한국어로 만들어줘.\n"
        f"{detail_part}\n\n"
        "출력은 반드시 순수 JSON:\n"
        "{\n"
        '  "title": "string",\n'
        '  "alt_names": ["string", ...],\n'
        '  "confidence": 0.0,\n'
        '  "card": "텍스트... (코드블록 없이, 줄바꿈은 실제 줄바꿈으로)"\n'
        "}"
    )
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role":"system","content":sys_prompt
        },{
            "role":"user",
            "content":[
                {"type":"text","text":user_prompt},
                {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{b64}"}}
            ]
        }],
        max_tokens=850 if verbose else 550,
        temperature=0.2,
    )
    txt = resp.choices[0].message.content
    try:
        cleaned = txt.replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned)
    except Exception:
        return {"title":"", "alt_names":[], "confidence":0.0, "card": txt}
def recommend_similar_games(meta_or_title) -> str:
    """
    메타(카테고리/메커닉/난이도 등) 또는 제목만으로도
    한국어로 비슷한 게임 5개 내외 추천 (한 줄당 '이름 — 이유').
    - 마크다운 금지, 코드블록 금지
    """
    if isinstance(meta_or_title, dict):
        seed = f"메타데이터: {meta_or_title}"
    else:
        seed = f"제목: {meta_or_title}"

    sys_prompt = "You recommend similar board games. Use Korean. No markdown."
    user_prompt = (
        "아래 정보를 바탕으로 비슷한 보드게임을 3~5개 추천해줘. "
        "각 항목은 '게임이름 — 간단 이유' 한 줄로만. "
        "마크다운, 목록 기호, 번호 금지. 코드블록 금지.\n\n"
        f"{seed}"
    )

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role":"system","content":sys_prompt},
            {"role":"user","content":user_prompt}
        ],
        max_tokens=300,
        temperature=0.5
    )
    return resp.choices[0].message.content.strip()