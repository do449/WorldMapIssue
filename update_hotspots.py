import os
import json
import re
import requests
from datetime import datetime, timezone
from collections import Counter
from geopy.geocoders import Nominatim

DENY_SOURCES = (
    "einpresswire", "prnewswire", "businesswire", "globenewswire",
    "accesswire", "google", "msn", "yahoo", "menafn", "cbnc", "slashgear",
    "shopping", "hotdeal", "coupang", "pagesix", "tmz", "benzinga", "marketbeat"
)

# 항목 6: 뉴스레터 환영 글·브리핑 구독·팟캐스트·쇼핑/가격·안내성·퀴즈 등 홍보성/비뉴스 글 원천 제외
PROMO_TITLE_REGEX = re.compile(
    r"("
    r"\bwelcome\s+to\b|"
    r"\bnewsletter\b|\bmorning\s+briefing\b|\bevening\s+briefing\b|\bdaily\s+briefing\b|\bweekly\s+roundup\b|"
    r"\bsign\s*up\s*(for|to)\b|\bsubscribe\s*(now|today|to)\b|"
    r"\bpodcast\b|\bepisode\s+#?\d+\b|\blisten\s+now\b|"
    r"\bdeal(s)?\s+of\s+the\b|\bbest\s+deals?\b|\bpromo\s+code\b|\bcoupon\b|\bdiscount\b|\bgift\s+guide\b|"
    r"\bwhere\s+to\s+buy\b|\bworth\s+buying\b|\bprice\s+drop\b|\breview\s*:|\bhands-on\b|\bunboxing\b|"
    r"\bhow\s+to\s+(watch|stream|check|find|apply|renew|get|fix|use)\b|\bwhere\s+to\s+watch\b|"
    r"\bhoroscope\b|\bzodiac\b|\blottery\b|\bcrossword\b|\bwordle\b|\bquiz\s*:|\bsponsored\b|\badvertorial\b|"
    r"^preview\s*:|^watch\s+live\s*:|"
    r"뉴스레터|환영합니다|구독\s*안내|팟캐스트|특가|최저가|할인\s*코드|운세|정답\s*공개"
    r")",
    re.IGNORECASE,
)

# 주요 국가 대표 좌표 (지도 정중앙/수도 기준 정확한 위치 고정)
COUNTRY_COORDS = {
    "US": (38.9072, -77.0369, "미국"),
    "JP": (35.6762, 139.6503, "일본"),
    "IN": (28.6139, 77.2090, "인도"),
    "FR": (48.8566, 2.3522, "프랑스"),
    "KR": (37.5665, 126.9780, "대한민국"),
    "GB": (51.5074, -0.1278, "영국"),
    "DE": (52.5200, 13.4050, "독일"),
    "CN": (39.9042, 116.4074, "중국"),
    "BR": (-15.7975, -47.8919, "브라질"),
    "AU": (-35.2809, 149.1300, "오스트레일리아"),
    "CA": (45.4215, -75.6972, "캐나다"),
    "IT": (41.9028, 12.4964, "이탈리아"),
    "ES": (40.4168, -3.7038, "스페인"),
    "UA": (50.4501, 30.5234, "우크라이나"),
    "SG": (1.3521, 103.8198, "싱가포르"),
    "EG": (30.0444, 31.2357, "이집트"),
    "KE": (-1.2921, 36.8219, "케냐"),
}


def extract_api_key():
    with open('index.html', 'r', encoding='utf-8') as f:
        content = f.read()
    match = re.search(r"NEWS_API_KEY\s*=\s*'([^']+)'", content)
    if match:
        return match.group(1)
    return None


def is_clean_hotspot_title(title, desc=""):
    t = (title or "").strip()
    if len(t) < 16:
        return False
    combined = f"{t} {(desc or '')[:200]}"
    if PROMO_TITLE_REGEX.search(combined):
        return False
    return True


def post_process_ko(translated, orig):
    out = (translated or "").strip()
    orig_l = (orig or "").lower()
    if re.search(r"\bjensen\s+huang\b", orig_l) or (re.search(r"\bhuang\b", orig_l) and re.search(r"\b(nvidia|ceo|chip|ai)\b", orig_l)):
        out = re.sub(r"(후안|후앙|황)\s*CEO", "젠슨 황 CEO", out)
        out = re.sub(r"젠슨\s*후안|젠슨\s*후앙", "젠슨 황", out)
    if ("高市" in orig or "takaichi" in orig_l) and ("小池" not in orig and "koike" not in orig_l):
        out = out.replace("고이케", "다카이치")
    if re.search(r"\bsupreme\s+court\s+justice\b|\bassociate\s+justice\b", orig_l) and not re.search(r"\bchief\s+justice\b", orig_l):
        out = out.replace("대법원장", "대법관")
    if re.search(r"\bminister\b", orig_l) and not re.search(r"\bprime\s*minister\b|\bpremier\b|\bchancellor\b", orig_l):
        out = out.replace("총리", "장관")
    return out


def translate_text(text, tl):
    if not text:
        return ""
    for url, params, mode in [
        ("https://translate.googleapis.com/translate_a/t", {"client": "dict-chrome-ex", "sl": "auto", "tl": tl, "q": text}, "t"),
        ("https://translate.googleapis.com/translate_a/single", {"client": "gtx", "sl": "auto", "tl": tl, "dt": "t", "q": text}, "gtx"),
    ]:
        try:
            r = requests.get(url, params=params, timeout=8)
            if r.status_code == 200:
                data = r.json()
                if mode == "t" and isinstance(data, list) and data:
                    first = data[0]
                    res = first[0] if isinstance(first, list) else str(first)
                    if res and res.strip():
                        return post_process_ko(res, text) if tl == "ko" else res.strip()
                elif mode == "gtx" and isinstance(data, list) and data and isinstance(data[0], list):
                    res = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0])
                    if res and res.strip():
                        return post_process_ko(res, text) if tl == "ko" else res.strip()
        except Exception:
            pass
    return text


def main():
    api_key = extract_api_key()
    if not api_key:
        print("API Key not found.")
        return

    url = f"https://newsdata.io/api/1/latest?apikey={api_key}&category=top&language=en&removeduplicate=1"
    res = requests.get(url, timeout=15)
    if res.status_code != 200:
        print("Failed to fetch news", res.text)
        return

    data = res.json()
    articles = data.get('results', [])

    country_counts = Counter()
    country_to_article = {}
    country_to_single_article = {}

    for article in articles:
        src_id = (article.get('source_id') or '').lower()
        link = (article.get('link') or '').lower()
        if any(bad in src_id or bad in link for bad in DENY_SOURCES):
            continue
        countries = article.get('country')
        title = (article.get('title') or '').strip()
        desc = (article.get('description') or '').strip()
        if not is_clean_hotspot_title(title, desc) or not countries or not isinstance(countries, list):
            continue
        valid_countries = [c.lower() for c in countries if c and c.lower() != 'world']
        if not valid_countries or len(valid_countries) > 2:
            continue
        for c_lower in valid_countries:
            country_counts[c_lower] += 1
            if len(valid_countries) == 1 and c_lower not in country_to_single_article:
                country_to_single_article[c_lower] = title
            if c_lower not in country_to_article:
                country_to_article[c_lower] = title

    top_countries = country_counts.most_common(12)
    geolocator = Nominatim(user_agent="WorldMapIssue_HotspotsUpdater/4.0")

    hotspots = []
    seen_codes = set()
    for c_name, count in top_countries:
        if c_name == 'world':
            continue
        try:
            location = geolocator.geocode(c_name, language="ko", addressdetails=True, timeout=10)
            if location:
                raw_addr = location.raw.get('address', {}) if hasattr(location, 'raw') else {}
                code = (raw_addr.get('country_code') or '').upper()
                if not code or code in seen_codes:
                    continue
                seen_codes.add(code)
                chosen_title = country_to_single_article.get(c_name) or country_to_article[c_name]
                if code in COUNTRY_COORDS:
                    lat, lng, ko_name = COUNTRY_COORDS[code]
                else:
                    lat, lng = location.latitude, location.longitude
                    ko_name = location.address.split(',')[0].strip()
                hotspots.append({
                    'name': ko_name,
                    'code': code,
                    'lat': lat,
                    'lng': lng,
                    'title': chosen_title,
                    'titleKo': translate_text(chosen_title, "ko"),
                    'titleJa': translate_text(chosen_title, "ja"),
                    'mentions': count
                })
                if len(hotspots) == 5:
                    break
        except Exception as e:
            print(f"Error geocoding {c_name}: {e}")

    fallback_pool = [
        {"lng": -77.0369, "lat": 38.9072, "name": "미국", "code": "US", "title": "United States Top National Headlines", "titleKo": "미국 주요 국내 뉴스 헤드라인", "titleJa": "米国主要ニュースヘッドライン"},
        {"lng": 139.6503, "lat": 35.6762, "name": "일본", "code": "JP", "title": "Japan Top National Headlines", "titleKo": "일본 주요 국내 뉴스 헤드라인", "titleJa": "日本主要ニュースヘッドライン"},
        {"lng": 77.2090, "lat": 28.6139, "name": "인도", "code": "IN", "title": "India Top National Headlines", "titleKo": "인도 주요 국내 뉴스 헤드라인", "titleJa": "インド主要ニュースヘッドライン"},
        {"lng": 2.3522, "lat": 48.8566, "name": "프랑스", "code": "FR", "title": "France Top National Headlines", "titleKo": "프랑스 주요 국내 뉴스 헤드라인", "titleJa": "フランス主要ニュースヘッドライン"},
        {"lng": 126.9780, "lat": 37.5665, "name": "대한민국", "code": "KR", "title": "South Korea Top National Headlines", "titleKo": "대한민국 주요 국내 뉴스 헤드라인", "titleJa": "韓国主要ニュースヘッドライン"}
    ]
    for fb in fallback_pool:
        if len(hotspots) >= 5:
            break
        if fb["code"] not in seen_codes:
            seen_codes.add(fb["code"])
            hotspots.append(fb)

    payload = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "criteria": "Top global headline coverage frequency (updated every 6h via GitHub Actions; press-release wires, newsletters, and promos excluded)",
        "items": hotspots
    }

    with open('hotspots.json', 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
