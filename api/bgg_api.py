import time
import requests
import xml.etree.ElementTree as ET

BASE = "https://boardgamegeek.com/xmlapi2"

def _get(url, params=None, retries=3, delay=1.5):
    for i in range(retries):
        r = requests.get(url, params=params, timeout=15)
        if r.status_code == 200:
            return r.text
        # BGG는 종종 202/429 등의 대기 응답을 주므로 살짝 대기 후 재시도
        time.sleep(delay)
    r.raise_for_status()
    return r.text

def search_candidates(title: str, limit: int = 5):
    """
    BGG XML API로 제목 검색. 상위 limit개 반환.
    반환: [{id, name, year}, ...]
    """
    if not title:
        return []
    # ★ type 파라미터 제거 (Catan, Monopoly 등 일부는 type=boardgame 으로 안 나옴)
    text = _get(f"{BASE}/search", params={"query": title})
    root = ET.fromstring(text)
    out = []
    for item in root.findall("item"):
        gid = item.get("id")
        name_el = item.find("name")
        year_el = item.find("yearpublished")
        name = name_el.get("value") if name_el is not None else ""
        year = int(year_el.get("value")) if year_el is not None else None
        out.append({"id": int(gid), "name": name, "year": year})
        if len(out) >= limit:
            break
    return out


def get_game_meta(bgg_id: int) -> dict:
    """
    BGG XML API로 상세 조회(평점/인원/시간/연령/카테고리/메커닉 포함).
    반환: dict(meta)
    """
    text = _get(f"{BASE}/thing", params={"id": bgg_id, "stats": 1, "type": "boardgame"})
    root = ET.fromstring(text)
    item = root.find("item")
    if item is None:
        return {}

    def _val(path, attr="value", cast=str, default=None):
        el = item.find(path)
        if el is None:
            return default
        v = el.get(attr)
        if v is None:
            return default
        try:
            return cast(v)
        except:
            return default

    title = _val("name[@type='primary']", "value", str, "")
    year = _val("yearpublished", "value", int, None)
    min_players = _val("minplayers", "value", int, None)
    max_players = _val("maxplayers", "value", int, None)
    playing_time = _val("playingtime", "value", int, None)
    min_age = _val("minage", "value", int, None)
    thumb = _val("thumbnail", None, str, None)  # text node 없어서 아래서 처리
    image = _val("image", None, str, None)

    # 텍스트 노드로 되어 있는 썸네일/이미지 처리
    thumb_el = item.find("thumbnail")
    if thumb_el is not None and thumb_el.text:
        thumb = thumb_el.text.strip()
    img_el = item.find("image")
    if img_el is not None and img_el.text:
        image = img_el.text.strip()

    # 카테고리/메커닉
    cats = []
    mechs = []
    for link in item.findall("link"):
        if link.get("type") == "boardgamecategory":
            cats.append(link.get("value"))
        elif link.get("type") == "boardgamemechanic":
            mechs.append(link.get("value"))

    # 평점(평균)
    rating_avg = None
    ratings = item.find("statistics/ratings")
    if ratings is not None:
        avg_el = ratings.find("average")
        if avg_el is not None and avg_el.get("value"):
            try:
                rating_avg = float(avg_el.get("value"))
            except:
                rating_avg = None

    # 설명(영문 긴 텍스트)
    desc = ""
    desc_el = item.find("description")
    if desc_el is not None and desc_el.text:
        desc = desc_el.text.strip()

    meta = {
        "bgg_id": bgg_id,
        "title": title,
        "year": year,
        "min_players": min_players,
        "max_players": max_players,
        "playing_time": playing_time,
        "min_age": min_age,
        "categories": cats,
        "mechanics": mechs,
        "rating_average": rating_avg,
        "thumbnail": thumb,
        "image": image,
        "description": desc,
    }
    return meta
