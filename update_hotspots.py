import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import requests

# 항목 1 & 6: NewsData 429/Nominatim 장애와 무관하게 100% 동작하는 공신력 글로벌 직통 RSS 파이프라인!
GLOBAL_RSS_CANDIDATES = [
    {
        "code": "US", "name": "미국", "lat": 38.9072, "lng": -77.0369, "lang": "en",
        "feeds": [
            "https://rss.nytimes.com/services/xml/rss/nyt/US.xml",
            "https://www.cbsnews.com/latest/rss/us",
            "https://feeds.npr.org/1003/rss.xml",
        ],
    },
    {
        "code": "JP", "name": "일본", "lat": 35.6762, "lng": 139.6503, "lang": "ja",
        "feeds": [
            "https://www.nhk.or.jp/rss/news/cat0.xml",
            "https://toyokeizai.net/list/feed/rss",
        ],
    },
    {
        "code": "KR", "name": "대한민국", "lat": 37.5665, "lng": 126.9780, "lang": "ko",
        "feeds": [
            "https://www.yna.co.kr/rss/politics.xml",
            "https://www.yna.co.kr/rss/society.xml",
            "https://www.yna.co.kr/rss/news.xml",
        ],
    },
    {
        "code": "FR", "name": "프랑스", "lat": 48.8566, "lng": 2.3522, "lang": "fr",
        "feeds": [
            "https://www.francetvinfo.fr/france.rss",
            "https://www.lemonde.fr/politique/rss_full.xml",
        ],
    },
    {
        "code": "IN", "name": "인도", "lat": 28.6139, "lng": 77.2090, "lang": "en",
        "feeds": [
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://indianexpress.com/section/india/feed/",
        ],
    },
    {
        "code": "GB", "name": "영국", "lat": 51.5074, "lng": -0.1278, "lang": "en",
        "feeds": [
            "https://feeds.bbci.co.uk/news/uk/rss.xml",
            "https://www.theguardian.com/uk-news/rss",
        ],
    },
    {
        "code": "DE", "name": "독일", "lat": 52.5200, "lng": 13.4050, "lang": "de",
        "feeds": [
            "https://www.tagesschau.de/inland/index~rss2.xml",
            "https://www.spiegel.de/politik/deutschland/index.rss",
        ],
    },
    {
        "code": "AU", "name": "오스트레일리아", "lat": -35.2809, "lng": 149.1300, "lang": "en",
        "feeds": [
            "https://www.abc.net.au/news/feed/51120/rss.xml",
            "https://www.theguardian.com/australia-news/rss",
        ],
    },
]

PROMO_TITLE_REGEX = re.compile(
    r"("
    r"\bwelcome\s+to\b|\bnewsletter\b|\bmorning\s+briefing\b|\bevening\s+briefing\b|\bdaily\s+briefing\b|\bweekly\s+roundup\b|"
    r"\bsign\s*up\s*(for|to)\b|\bsubscribe\s*(now|today|to)\b|\bpodcast\b|\bepisode\s+#?\d+\b|\blisten\s+now\b|"
    r"\bdeal(s)?\s+of\s+the\b|\bbest\s+deals?\b|\bpromo\s+code\b|\bcoupon\b|\bdiscount\b|\bgift\s+guide\b|"
    r"\bwhere\s+to\s+buy\b|\bworth\s+buying\b|\bprice\s+drop\b|\breview\s*:|\bhands-on\b|\bunboxing\b|"
    r"\bhow\s+to\s+(watch|stream|check|find|apply|renew|get|fix|use)\b|\bwhere\s+to\s+watch\b|"
    r"\bhoroscope\b|\bzodiac\b|\blottery\b|\bcrossword\b|\bwordle\b|\bquiz\s*:|\bsponsored\b|\badvertorial\b|"
    r"^preview\s*:|^watch\s+live\s*:|"
    r"뉴스레터|환영합니다|구독\s*안내|팟캐스트|특가|최저가|할인\s*코드|운세|정답\s*공개|\[부고\]|\[인사\]|\[동정\]"
    r")",
    re.IGNORECASE,
)

HEADERS = {"User-Agent": "WorldMapIssue-HotspotsBot/5.0 (+https://do449.github.io/WorldMapIssue/)"}


def clean_text(raw):
    if not raw:
        return ""
    s = re.sub(r"<[^>]+>", " ", str(raw))
    s = re.sub(r"\.{3,}", "…", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def is_clean_hotspot_title(title, desc=""):
    t = clean_text(title)
    if len(t) < 16:
        return False
    combined = f"{t} {clean_text(desc)[:200]}"
    if PROMO_TITLE_REGEX.search(combined):
        return False
    return True


def parse_rss_pubdate(raw_date):
    if not raw_date:
        return None
    s = raw_date.strip()
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def post_process_ko(translated, orig, country_code=""):
    out = clean_text(translated)
    orig_l = (orig or "").lower()
    if re.search(r"\bjensen\s+huang\b", orig_l) or (re.search(r"\bhuang\b", orig_l) and re.search(r"\b(nvidia|ceo|chip|ai)\b", orig_l)):
        out = re.sub(r"(?:젠슨\s*)?(?:후안|후앙|황)\s*CEO", "젠슨 황 CEO", out)
        out = re.sub(r"젠슨\s*(?:후안|후앙)", "젠슨 황", out)
    if ("高市" in orig or "takaichi" in orig_l) and ("小池" not in orig and "koike" not in orig_l):
        out = out.replace("고이케", "다카이치")
    if country_code == "AU" and not re.search(r"\b(uk|britain|british|starmer|london|labour)\b", orig_l):
        out = re.sub(r"영국\s*노동당", "호주 노동당", out)
    if re.search(r"\bafd\b|alternative\s+f[üu]r\s+deutschland", orig_l):
        out = re.sub(r"(?:독일\s*대체당|독일을\s*위한\s*대안|독일\s*대안당)", "\uE001", out, flags=re.I)
        out = re.sub(r"\bAfD\b|에이에프디", "\uE001", out, flags=re.I)
        for _ in range(3):
            out = re.sub(r"\uE001\s*\(\s*\uE001\s*\)", "\uE001", out)
        out = out.replace("\uE001", "독일 대안당(AfD)")
    if re.search(r"\bsupreme\s+court\s+justice\b|\bassociate\s+justice\b", orig_l) and not re.search(r"\bchief\s+justice\b", orig_l):
        out = out.replace("대법원장", "대법관")
    if re.search(r"\bchief\s+minister\b|\bstate\s+premier\b", orig_l) and not re.search(r"\bprime\s*minister\b", orig_l):
        out = re.sub(r"(?<!주)총리", "주총리", out)
    elif re.search(r"\bminister\b", orig_l) and not re.search(r"\bprime\s*minister\b|\bpremier\b|\bchancellor\b", orig_l):
        out = out.replace("총리", "장관")
    if re.search(r"\bbundesrat\b", orig_l):
        out = re.sub(r"(?:독일\s*)?(?:연방참의원|연방상원|참의원|\bBundesrat\b)", "\uE002", out, flags=re.I)
        for _ in range(2):
            out = re.sub(r"\uE002\s*\(\s*\uE002\s*\)", "\uE002", out)
        out = out.replace("\uE002", "독일 연방상원")
    if re.search(r"\bthe\s+hindu\b", orig_l):
        out = re.sub(r"(?:더\s*힌두|힌두교\s*가이드|더\s*힌두교|\bThe\s+Hindu\b)", "\uE003", out, flags=re.I)
        for _ in range(2):
            out = re.sub(r"\uE003\s*\(\s*\uE003\s*\)", "\uE003", out)
        out = out.replace("\uE003", "더 힌두(The Hindu)")
    out = out.replace("네츠조", "날조")
    out = re.sub(r"\bBas-Rhin\b", "바랭", out, flags=re.I)
    out = re.sub(r"\bRoad\s+Rage\b", "보복 운전", out, flags=re.I)
    out = re.sub(r"([가-힣])(이|가|도|은|는|만)(있|없)(습|었|는|을|어|다|게)", r"\1\2 \3\4", out)
    return out


def translate_text(text, tl, country_code=""):
    if not text:
        return ""
    for url, params, mode in [
        ("https://translate.googleapis.com/translate_a/single", {"client": "gtx", "sl": "auto", "tl": tl, "dt": "t", "q": text}, "gtx"),
        ("https://translate.googleapis.com/translate_a/t", {"client": "dict-chrome-ex", "sl": "auto", "tl": tl, "q": text}, "t"),
    ]:
        try:
            r = requests.get(url, params=params, timeout=10, headers=HEADERS)
            if r.status_code == 200:
                data = r.json()
                res = ""
                if mode == "gtx" and isinstance(data, list) and data and isinstance(data[0], list):
                    res = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0])
                elif mode == "t" and isinstance(data, list) and data:
                    first = data[0]
                    res = first[0] if isinstance(first, list) else str(first)
                res = clean_text(res)
                if res:
                    return post_process_ko(res, text, country_code) if tl == "ko" else res
        except Exception:
            pass
    return clean_text(text)


def fetch_best_rss_item(country_cfg, now_utc):
    cutoff = now_utc - timedelta(hours=36)
    best = None
    for feed_url in country_cfg["feeds"]:
        try:
            r = requests.get(feed_url, timeout=12, headers=HEADERS)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for elem in items[:15]:
                title_el = elem.find("title")
                if title_el is None:
                    title_el = elem.find("{http://www.w3.org/2005/Atom}title")
                desc_el = elem.find("description")
                if desc_el is None:
                    desc_el = elem.find("{http://www.w3.org/2005/Atom}summary")
                pub_el = elem.find("pubDate")
                if pub_el is None:
                    pub_el = elem.find("{http://www.w3.org/2005/Atom}updated") or elem.find("{http://www.w3.org/2005/Atom}published")
                title = clean_text(title_el.text if title_el is not None else "")
                desc = clean_text(desc_el.text if desc_el is not None else "")
                if not is_clean_hotspot_title(title, desc):
                    continue
                pub_dt = parse_rss_pubdate(pub_el.text if pub_el is not None else "")
                if pub_dt and pub_dt < cutoff:
                    continue
                score_ts = pub_dt.timestamp() if pub_dt else (now_utc - timedelta(hours=12)).timestamp()
                if best is None or score_ts > best["ts"]:
                    best = {"title": title, "ts": score_ts, "pubDate": pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else ""}
            if best is not None:
                break
        except Exception as e:
            print(f"[{country_cfg['code']}] RSS error on {feed_url}: {e}")
    return best


def main():
    now_utc = datetime.now(timezone.utc)
    picked = []
    # 우선순위 상위 5개 주요국(US, JP, KR, FR, IN) + 예비(GB, DE, AU)에서 최신 실기사 수집
    for cfg in GLOBAL_RSS_CANDIDATES:
        item = fetch_best_rss_item(cfg, now_utc)
        if not item:
            continue
        raw_title = item["title"]
        lang = cfg["lang"]
        title_en = raw_title if lang == "en" else translate_text(raw_title, "en", cfg["code"])
        title_ko = post_process_ko(raw_title, raw_title, cfg["code"]) if lang == "ko" else translate_text(raw_title, "ko", cfg["code"])
        title_ja = raw_title if lang == "ja" else translate_text(raw_title, "ja", cfg["code"])
        picked.append({
            "name": cfg["name"],
            "code": cfg["code"],
            "lat": cfg["lat"],
            "lng": cfg["lng"],
            "title": title_en,
            "titleKo": title_ko,
            "titleJa": title_ja,
            "pubDate": item["pubDate"],
        })
        if len(picked) >= 5:
            break

    if len(picked) < 3:
        print(f"Error: only fetched {len(picked)} live items; aborting overwrite so stale timestamp is preserved accurately.")
        return

    if len(picked) < 5:
        print(f"Warning: only fetched {len(picked)} live items; preserving existing items if available.")
        try:
            with open("hotspots.json", "r", encoding="utf-8") as f:
                old = json.load(f).get("items", [])
            seen = {x["code"] for x in picked}
            for o in old:
                if o.get("code") not in seen and is_clean_hotspot_title(o.get("title", "")):
                    picked.append(o)
                    seen.add(o.get("code"))
                    if len(picked) >= 5:
                        break
        except Exception:
            pass

    payload = {
        "updatedAt": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scheduleHours": 6,
        "criteria": "Top 5 global major-outlet headlines (auto-updated every 4–6h via direct RSS; PR wires & newsletters excluded)",
        "items": picked[:5],
    }

    with open("hotspots.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Updated hotspots.json cleanly at {payload['updatedAt']} with {len(payload['items'])} items.")


if __name__ == "__main__":
    main()
