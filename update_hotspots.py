import json
import os
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    r"^preview\s*:|^watch\s+live\s*:|^\[?now\s+streaming\]?|【配信中】|"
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
    out = re.sub(r"(?:베|벡)\s*chtel|\bBechtel\b", "벡텔", out, flags=re.I)
    # 중국: WAICO(WTO 오기 교정) 및 FM(외교부장/외교부)
    if re.search(r"세계인공지능협력기구|waico", orig_l + " " + out, flags=re.I):
        out = re.sub(r"세계인공지능협력기구\s*\(\s*(?:WTO|Waico|waico|WAICO)\s*\)", "세계인공지능협력기구(WAICO)", out)
        out = re.sub(r"\bWaico\b", "WAICO", out)
    if country_code == "CN" or re.search(r"\b(wang\s*yi|foreign\s+minister|foreign\s+ministry|waico|g20|shanghai|beijing|chinese\s+fm)\b", orig_l) or re.search(r"중국\s*FM|왕이|외교부|WAICO|G20|정상회담", out):
        out = re.sub(r"중국\s*FM\b", "중국 외교부장", out)
        out = re.sub(r"[:：]\s*FM\b", " · 외교부", out)
        out = re.sub(r"(?<![A-Za-z])FM(?![A-Za-z])", "외교부장", out)
    # 미국: 루비오 국무장관, Killing
    if "rubio" in orig_l or "루비오" in out:
        out = re.sub(r"(마르코\s*)?루비오(?:\s*\(Marco\s+Rubio\))?\s*총리는", r"\1루비오 국무장관은", out)
        out = re.sub(r"(마르코\s*)?루비오(?:\s*\(Marco\s+Rubio\))?\s*총리가", r"\1루비오 국무장관이", out)
        out = re.sub(r"(마르코\s*)?루비오(?:\s*\(Marco\s+Rubio\))?\s*총리를", r"\1루비오 국무장관을", out)
        out = re.sub(r"(마르코\s*)?루비오(?:\s*\(Marco\s+Rubio\))?\s*총리", r"\1루비오 국무장관", out)
    out = re.sub(r"보복\s*운전\s*Killing", "보복 운전 살인 사건", out, flags=re.I)
    out = re.sub(r"\bKilling\b", "살인 사건", out)
    # 인도: 광산 구조팀, CPI 주 서기장, 비노이 비스와암 통일, CM/DSP/FIR/Modi
    if re.search(r"\b(mine\s*rescue|miners?|mining|coal\s*mine|mine\s*explosion)\b", orig_l) or re.search(r"광산|광부|지뢰\s*구조", out):
        out = re.sub(r"지뢰\s*구조\s*팀", "광산 구조팀", out)
        out = re.sub(r"지뢰\s*구조", "광산 구조", out)
        out = re.sub(r"지뢰\s*폭발", "광산 폭발", out)
    out = re.sub(r"CPI\s*국무장관", "인도공산당(CPI) 주 서기장", out)
    out = re.sub(r"(?<![A-Za-z])Binoy\s+Viswam(?![A-Za-z])|비노이\s*비스왐|비노이\s*비스와암", "비노이 비스와암", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Modi(?![A-Za-z])", "모디", out)
    if country_code == "IN" or re.search(r"\b(india|indian|modi|bengal|bihar|delhi|kerala|patna|sonia\s+gandhi|adhikari|viswam|cpi)\b", orig_l) or re.search(r"인도|모디|서벵골|비하르|델리|소니아\s*간디|아디카리|비노이\s*비스와암", out):
        out = re.sub(r"(?<![A-Za-z])CM\s+아디카리(?:\(Adhikari\))?", "아디카리 주총리", out)
        out = re.sub(r"(?<![A-Za-z])CM(?![A-Za-z])", "주총리", out)
        out = re.sub(r"은퇴한\s*DSP", "퇴직 경찰 경정", out)
        out = re.sub(r"(?<![A-Za-z])DSP(?![A-Za-z])", "경찰 경정", out)
        out = re.sub(r"(?<![A-Za-z])FIR(?![A-Za-z])", "경찰 고발장", out)
        out = re.sub(r"(?<![A-Za-z])Adhikari(?![A-Za-z])", "아디카리", out)
        out = re.sub(r"(?<![A-Za-z])West\s+Bengal(?![A-Za-z])", "서벵골", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])crore(?![A-Za-z])", "천만", out, flags=re.I)
    # 브라질: 여성혐오 처벌 법안, 하원에서 계류 중인
    if country_code == "BR" or re.search(r"\b(câmara|camara|misoginia|misogyny|congresso|pl\s+da|brasil|brazil|lula)\b", orig_l) or re.search(r"Misogyny\s*PL|회의소에서\s*정체된", out):
        out = re.sub(r"회의소에서\s*정체된\s*Misogyny\s*PL", "하원에서 계류 중인 여성혐오 처벌 법안", out, flags=re.I)
        out = re.sub(r"Misogyny\s*PL", "여성혐오 처벌 법안", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Misogyny(?![A-Za-z])", "여성혐오", out, flags=re.I)
        out = re.sub(r"회의소에서\s*정체된", "하원에서 계류 중인", out)
        out = re.sub(r"회의소에서", "하원에서", out)
    # 이집트: 주가(정부 오역), 마드불리, 앤디 번햄, Youm7 꼬리 제거
    out = re.sub(r"(?:^|\s)출처\s*[:：]\s*(?:Al-Youm\s+Al-Sabaa|Youm7|일곱\s*번째\s*날)[\s\S]*$", "", out, flags=re.I)
    if country_code == "EG" or re.search(r"مدبول|الدولة|مصر|القاهرة|madbouly|egypt|cairo", orig or "", flags=re.I) or re.search(r"마드불리|Madbouly|이집트\s*파운드", out):
        out = re.sub(r"모스타파\s*마드불리\s*\(\s*Mostafa\s+Madbouly\s*\)", "모스타파 마드불리", out, flags=re.I)
        out = re.sub(r"(?:총리인\s*)?(?<![A-Za-z])Mostafa\s+Madbouly(?:\s*박사)?(?![A-Za-z])", "모스타파 마드불리 총리", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Madbouly(?![A-Za-z])", "마드불리", out, flags=re.I)
        out = out.replace("모스타파 마드불리 총리 총리", "모스타파 마드불리 총리")
        out = re.sub(r"(^|[\s\"‘“(])주가(?=\s)", r"\1정부가", out)
        out = re.sub(r"주정부(는|가|의|을|를|에)", r"정부\1", out)
        out = out.replace("주에서는", "정부는")
    out = re.sub(r"앤디\s*(?:버넘|번햄)\s*\(\s*Andy\s+Burnham\s*\)", "앤디 번햄", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Andy\s+Burnham(?![A-Za-z])", "앤디 번햄", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Burnham(?![A-Za-z])", "번햄", out, flags=re.I)
    # 호주: 크리켓 인명 및 99점 아웃 오역
    if country_code == "AU" or re.search(r"\b(inglis|travis\s+head|adelaide\s+oval|cricket|ashes|century|wicket|dismissed\s+for\s+\d+)\b", orig_l) or re.search(r"Inglis|Travis|애들레이드|잉글리스|99번의\s*이유로\s*해고", out):
        out = re.sub(r"(?<![A-Za-z])Josh\s+Inglis(?![A-Za-z])", "조시 잉글리스", out, flags=re.I)
        out = out.replace("조쉬 잉글리스", "조시 잉글리스")
        out = re.sub(r"(?<![A-Za-z])Inglis(?![A-Za-z])", "잉글리스", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Travis\s+Head(?![A-Za-z])", "트래비스 헤드", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])(?:Travis|Trav)(?![A-Za-z])", "트래비스", out)
        out = re.sub(r"(?<![A-Za-z])Head(?![A-Za-z])", "헤드", out)
        out = re.sub(r"(?<![A-Za-z])Adelaide\s+Oval(?![A-Za-z])", "애들레이드 오벌", out, flags=re.I)
        out = re.sub(r"(\d+)번의\s*이유로\s*해고당했습니다", r"\1점으로 아웃됐습니다", out)
        out = re.sub(r"(\d+)번의\s*이유로\s*해고(?:됐습니다|되었습니다|당했다|됐다|되었다|됨)?", r"\1점으로 아웃", out)
        out = re.sub(r"100년도\s*채\s*되지\s*않아", "센추리(100점)에 1점 모자라 아쉽게 아웃돼", out)
        out = re.sub(r"테스트\s*수세기", "테스트 매치 센추리(100득점)", out)
        out = re.sub(r"애들레이드\s*톤", "애들레이드 센추리(100득점)", out)
        out = re.sub(r"빠른\s*히트(?=:|\s|$)", "경기 핵심 요약", out)
    # 음역 괄호 중복 표기 범용 제거 (예: '비노이 비스와(비노이 비스와암)', '애들레이드 오벌(애들레이드 오벌)', '바랭(바랭)')
    def _dedup_ko_paren(m):
        before, inside = m.group(1), m.group(2)
        a = re.sub(r"\s+", "", before)
        b = re.sub(r"\s+", "", inside)
        if a == b:
            return before
        if a in b or b in a:
            return inside if len(b) >= len(a) else before
        min_l = min(len(a), len(b))
        pref = 0
        while pref < min_l and a[pref] == b[pref]:
            pref += 1
        if pref >= 2 and (pref / max(len(a), len(b)) >= 0.55 or pref >= 4):
            return inside if len(b) >= len(a) else before
        return m.group(0)
    out = re.sub(r"([가-힣]{2,}(?:\s+[가-힣]{1,8})?)\s*\(\s*([가-힣]{2,}(?:\s+[가-힣]{1,8})?)\s*\)", _dedup_ko_paren, out)
    # Youm7/Al-Youm Al-Sabea(Sabaa) 꼬리 및 Leia mais/자세히 보기 잘린 꼬리 제거
    out = re.sub(r"(?:^|\s)출처\s*[:：]\s*(?:Al-Youm\s+Al-Sab(?:aa|ea)|Youm7|일곱\s*번째\s*날)[\s\S]*$", "", out, flags=re.I)
    out = re.sub(r"\s*(?:자세히\s*보기|더\s*읽기|leia\s+mais|read\s+more)(?:\s*\([^)]*\)?)?\s*$", "", out, flags=re.I)
    if re.search(r"\bsteril(ity|e|iz)", orig_l) and re.search(r"\b(eye\s*drop|recall|infect|pharma|drug|medical|health|안약|점안액|감염|리콜)\b", orig_l + " " + out):
        out = out.replace("불임", "멸균(무균성)")
    if re.search(r"\bSTF\b|연방대법원", out):
        out = re.sub(r"연방대법원\s*\(STF\)\s*장관", "연방대법원(STF) 대법관", out)
        out = re.sub(r"((?:Edson\s+)?Fachin|파킹|모라이스|푸스|바호주|지누|토폴리)\s*장관", r"\1 대법관", out, flags=re.I)
    # WordPress 'The post ...' 꼬리 제거
    out = re.sub(r"\bThe\s+post\s+[\s\S]*?(?:appeared\s+first\s+on[^.]*\.?|$)", " ", out, flags=re.I)
    out = re.sub(r"([가-힣])(이|가|도|은|는|만)(있|없)(습|었|는|을|어|다|게)", r"\1\2 \3\4", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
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
        for attempt in range(2):
            try:
                r = requests.get(feed_url, timeout=15, headers=HEADERS)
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
                print(f"[{country_cfg['code']}] RSS error (attempt {attempt + 1}) on {feed_url}: {e}")
        if best is not None:
            break
    return best


def normalize_trans_key(text):
    s = clean_text(text).lower()
    s = re.sub(r"[^\w\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", "", s)
    return s[:72]


def safe_clip_for_translation(text, max_len=300):
    """문장·단어 중간 하드 슬라이스 방지 (Folha 'Leia mais (날짜)' 등 꼬리 제거 후 완전 문장/단어 경계 절단)."""
    s = clean_text(text)
    s = re.sub(r"\s*(?:leia\s+mais|saiba\s+mais|read\s+more|continue\s+reading|weiterlesen|lire\s+la\s+suite|자세히\s*보기|더\s*읽기)(?:\s*\([^)]*\)?)?\s*$", "", s, flags=re.I).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    m_all = list(re.finditer(r"[.!?。](?=\s|$)", cut))
    if m_all and m_all[-1].end() >= int(max_len * 0.45):
        return cut[:m_all[-1].end()].strip()
    sp = cut.rfind(" ")
    if sp >= int(max_len * 0.45):
        return cut[:sp].rstrip(",;:-–—(").strip() + "…"
    return cut.strip() + "…"


def batch_translate_ko(items_with_cc):
    """items_with_cc: list of (raw_text, country_code). Returns dict raw_text -> ko."""
    out_map = {}
    unique = []
    seen = set()
    for raw, cc in items_with_cc:
        t = safe_clip_for_translation(raw, 300)
        if not t or len(t) < 6:
            continue
        k = normalize_trans_key(t)
        if not k or k in seen:
            continue
        seen.add(k)
        unique.append((t, cc, k))

    # Batch up to 8 strings / 1300 encoded chars via dict-chrome-ex (clients5 fallback)
    chunks = []
    cur = []
    cur_len = 0
    for rec in unique:
        enc_len = len(requests.utils.quote(rec[0])) + 3
        if cur and (cur_len + enc_len > 1300 or len(cur) >= 8):
            chunks.append(cur)
            cur = []
            cur_len = 0
        cur.append(rec)
        cur_len += enc_len
    if cur:
        chunks.append(cur)

    def _translate_chunk(chunk):
        translated_list = None
        for host in ("translate.googleapis.com", "clients5.google.com"):
            try:
                params = [("client", "dict-chrome-ex"), ("sl", "auto"), ("tl", "ko")] + [("q", r[0]) for r in chunk]
                resp = requests.get(f"https://{host}/translate_a/t", params=params, timeout=6, headers=HEADERS)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list):
                        if len(chunk) == 1:
                            first = data[0]
                            translated_list = [first[0] if isinstance(first, list) else str(first)]
                        else:
                            translated_list = [e[0] if isinstance(e, list) else str(e) for e in data]
                        break
            except Exception:
                pass
        res_pairs = []
        if translated_list and len(translated_list) == len(chunk):
            for (raw_t, cc, norm_k), tr in zip(chunk, translated_list):
                tr_clean = clean_text(tr)
                if tr_clean and re.search(r"[\uac00-\ud7af]{2,}", tr_clean):
                    res_pairs.append((norm_k, post_process_ko(tr_clean, raw_t, cc)))
        return res_pairs

    with ThreadPoolExecutor(max_workers=6) as ex:
        for pairs in ex.map(_translate_chunk, chunks):
            for k, v in pairs:
                out_map[k] = v
    return out_map


def build_news_translations_cache(now_utc):
    """Pre-translate live RSS headlines & summaries for major countries into same-origin news_translations.json."""
    target_countries = ["AU", "BR", "DE", "JP", "CN", "IN", "US", "GB", "FR", "EG", "SG", "CA"]
    scripts_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts.js")
    if not os.path.exists(scripts_path):
        return
    with open(scripts_path, "r", encoding="utf-8") as f:
        js_src = f.read()

    # Extract general RSS URLs per country from scripts.js
    feeds_by_cc = {}
    for cc in target_countries:
        m_cc = re.search(rf'"{cc}"\s*:\s*\{{', js_src)
        if not m_cc:
            continue
        line_end = js_src.find("\n", m_cc.start())
        sub = js_src[m_cc.start():line_end if line_end > 0 else m_cc.start() + 8000]
        m_gen = re.search(r'"?general"?\s*:\s*\[([\s\S]*?)\]', sub)
        if not m_gen:
            continue
        urls = re.findall(r'"?url"?\s*:\s*[\'"](https?://[^\'"]+)[\'"]', m_gen.group(1))
        if urls:
            feeds_by_cc[cc] = urls[:3]

    def _fetch_feed(pair):
        cc, feed_url = pair
        items_out = []
        try:
            r = requests.get(feed_url, timeout=6, headers=HEADERS)
            if r.status_code != 200:
                return items_out
            root = ET.fromstring(r.content)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for elem in items[:8]:
                t_el = elem.find("title")
                if t_el is None:
                    t_el = elem.find("{http://www.w3.org/2005/Atom}title")
                d_el = elem.find("description")
                if d_el is None:
                    d_el = elem.find("{http://www.w3.org/2005/Atom}summary")
                title = clean_text(t_el.text if t_el is not None else "")
                desc = clean_text(d_el.text if d_el is not None else "")
                if title and len(title) >= 8:
                    items_out.append((title, cc))
                if desc and len(desc) >= 16 and desc.lower() != title.lower():
                    items_out.append((safe_clip_for_translation(desc, 300), cc))
        except Exception as e:
            print(f"[pretrans {cc}] RSS error on {feed_url}: {e}")
        return items_out

    feed_pairs = [(cc, u) for cc, urls in feeds_by_cc.items() for u in urls]
    collected = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res_list in ex.map(_fetch_feed, feed_pairs):
            collected.extend(res_list)

    ko_map = batch_translate_ko(collected)
    if len(ko_map) < 20:
        print(f"Warning: only pre-translated {len(ko_map)} entries; keeping existing news_translations.json if present.")
        return

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news_translations.json")
    payload = {
        "updatedAt": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(ko_map),
        "ko": ko_map,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Successfully updated news_translations.json with {len(ko_map)} Korean entries.")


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

    if len(picked) >= 3:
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
            "criteria": "Top 5 global major-outlet headlines (auto-updated every 3–6h via direct RSS; PR wires & newsletters excluded)",
            "items": picked[:5],
        }

        out_hs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotspots.json")
        with open(out_hs, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"Successfully updated hotspots.json with {len(payload['items'])} live RSS items at {payload['updatedAt']}.")
    else:
        print(f"Error: only fetched {len(picked)} live items; aborting hotspots.json overwrite so stale timestamp is preserved accurately.")

    build_news_translations_cache(now_utc)


if __name__ == "__main__":
    main()
