import hashlib
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import requests

GLOSSARY_VERSION = "2026-12-22-v1"

# 전 국가 표준 UTC 오프셋(시간): 일부 현지 RSS가 현지 시각을 UTC(+0000/Z)로 잘못 표기하는 미래 시각 자동 보정용
COUNTRY_UTC_OFFSETS = {
    "KR": 9.0, "JP": 9.0, "CN": 8.0, "HK": 8.0, "SG": 8.0, "ID": 7.0, "TH": 7.0,
    "BT": 6.0, "IN": 5.5, "TR": 3.0, "SA": 3.0, "RU": 3.0, "KE": 3.0,
    "ZA": 2.0, "EG": 2.0, "UA": 2.0, "DE": 1.0, "FR": 1.0, "NG": 1.0,
    "IT": 1.0, "ES": 1.0, "IS": 0.0, "AU": 11.0, "NZ": 13.0,
}

def normalize_future_pubdate(pub_dt, cc, now_utc):
    """생성 시각(now_utc)보다 미래인 기사 시각을 전 국가 공통으로 보정/차단."""
    if not pub_dt:
        return None
    if pub_dt <= now_utc + timedelta(minutes=2):
        return pub_dt
    offset_h = COUNTRY_UTC_OFFSETS.get(str(cc or "").upper(), 0.0)
    if offset_h > 0:
        adjusted = pub_dt - timedelta(hours=offset_h)
        if adjusted <= now_utc + timedelta(minutes=2):
            return adjusted
    # 오프셋 보정 후에도 미래이면 생성 시각을 넘지 않도록 안전 보정
    return now_utc - timedelta(minutes=5)
DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

TRANSLATION_GLOSSARY_PROMPT = """당신은 글로벌 국제뉴스 전문 한국어 번역가입니다.
입력으로 주어지는 각 국가 뉴스 제목·요약 JSON 배열을 자연스럽고 정확한 한국어 뉴스 문체로 번역하고, 반드시 아래 용어집과 규칙을 엄격히 준수하세요.

[필수 용어집 — 직함]
- Secretary of State (미국) → 국무장관 (절대 '총리'로 오역 금지)
- Chief Minister / State Premier / Ministerpräsident → 주총리 (연방 '총리'와 구분)
- Union Minister (인도) → 연방 장관 ('노조/연합 장관' 금지)
- Ministro do STF / Supreme Court Justice / Associate Justice → 대법관 ('장관'·'대법원장' 금지; Chief Justice/Presidente do STF만 '대법원장')
- Foreign Minister / FM → 외교부장(중국) 또는 외교장관 / 외교부 (로마자 'FM' 남기지 말 것)
- CPI State Secretary (인도) → 인도공산당(CPI) 주 서기장 ('국무장관' 금지)
- CM (인도 주정부) → 주총리, DSP (인도 경찰) → 경찰 경정, FIR (인도 형사) → 경찰 고발장
- Câmara dos Deputados / Câmara (브라질) → 하원 ('회의소' 금지), PL (Projeto de Lei) → 법안
- Bundestag → 독일 연방의회, Bundesrat → 독일 연방상원, Lok Sabha → 인도 하원(로크사바), Rajya Sabha → 인도 상원(라자사바)

[필수 용어집 — 인명 (단일 표기 통일 · 중복 괄호 금지)]
- Binoy Viswam → 비노이 비스와암
- Marco Rubio → 마르코 루비오 (성만 나오면 '루비오')
- Jensen Huang → 젠슨 황
- Sanae Takaichi / 高市早苗 → 다카이치 사나에 (성만 나오면 '다카이치', '고이케' 금지)
- Mostafa Madbouly → 모스타파 마드불리 (성만 나오면 '마드불리')
- Andy Burnham → 앤디 번햄
- Travis Head → 트래비스 헤드 (성만 나오면 '헤드')
- Josh Inglis → 조시 잉글리스 (성만 나오면 '잉글리스')
- Bechtel → 벡텔 ('베chtel' 같은 한영 혼용 금지)
- Narendra Modi → 모디, Edson Fachin → 에드송 파킹

[필수 용어집 — 기관·약칭·도메인]
- WAICO (World Artificial Intelligence Cooperation Organization) → 세계인공지능협력기구(WAICO) (절대 'WTO' 오기 금지)
- AfD (Alternative für Deutschland) → 독일 대안당(AfD)
- The Hindu → 더 힌두(The Hindu) ('힌두교' 금지)
- mine rescue team / coal mine → 광산 구조팀 / 탄광 ('지뢰 구조팀' 금지)
- sterility concerns (안약·의약품 리콜) → 멸균(무균성) 우려 ('불임' 오역 금지)
- 크리켓 dismissed for 99 → 99점으로 아웃 ('99번의 이유로 해고' 금지), century / ton → 센추리(100득점) ('수세기/톤' 금지), Adelaide Oval → 애들레이드 오벌
- advance to / reach MLS Cup (final) → MLS컵 결승 진출 ('우승'으로 오역 금지)
- 인도 수단위 crore → 1,000만 단위 (예: 6.85 crore = 6,850만, 절대 68억으로 오역 금지)
- 이집트 아랍어 الدولة(the state) → 정부 또는 국가 ('주가' 오역 금지)
- Road Rage Killing → 보복 운전 살인 사건 ('Killing' 미번역 금지)
- 호주 Labor Party → 호주 노동당 ('영국 노동당' 금지)

[출력 및 품질 규칙]
1. 한글 음역 뒤 동일·유사 한글을 괄호로 중복 표기하지 마세요 (예: '비노이 비스와(비노이 비스와암)', '애들레이드 오벌(애들레이드 오벌)' 금지).
2. 원문 끝의 'The post ... appeared first on ...', 'Leia mais (...)', '출처: Youm7 / Al-Youm Al-Sabaa / Al-Youm Al-Sabea' 같은 매체 꼬리 문구는 제거하세요.
3. 단어 중간에서 잘리지 않게 자연스러운 완결 문장 또는 단어 경계 '…'로 마무리하세요.
4. 반드시 지정된 JSON 스키마({"translations": [{"id": 0, "ko": "..."}]})로만 응답하고, 입력의 모든 id를 누락 없이 반환하세요."""

# 항목 1 & 6: NewsData 429/Nominatim 장애와 무관하게 100% 동작하는 공신력 글로벌 직통 RSS 파이프라인!
GLOBAL_RSS_CANDIDATES = [
    {
        "code": "US", "name": "미국", "region": "north_america", "lat": 39.8283, "lng": -98.5795, "lang": "en",
        "home_re": r"\b(u\.?s\.?|united\s+states|american|trump|biden|congress|senate|white\s+house|pentagon|fed\b|federal|washington|california|texas|florida|new\s+york)\b",
        "feeds": [
            "https://rss.nytimes.com/services/xml/rss/nyt/US.xml",
            "https://www.cbsnews.com/latest/rss/us",
            "https://feeds.npr.org/1003/rss.xml",
        ],
    },
    {
        "code": "JP", "name": "일본", "region": "asia", "lat": 36.1500, "lng": 137.8500, "lang": "ja",
        "home_re": r"(日本|東京|大阪|国会|首相|政府|日銀|円安|円高|自民|衆院|参院|防衛|経産|高市|石破|japan|tokyo|yen|boj|diet)",
        "feeds": [
            "https://www.nhk.or.jp/rss/news/cat0.xml",
            "https://toyokeizai.net/list/feed/rss",
        ],
    },
    {
        "code": "KR", "name": "대한민국", "region": "asia", "lat": 36.5500, "lng": 127.9500, "lang": "ko",
        "home_re": r"(한국|대한민국|서울|국회|정부|대통령|총리|금리|한은|수출|반도체|외교|안보|법안|예산|방산|korea|seoul)",
        "feeds": [
            "https://www.yna.co.kr/rss/economy.xml",
            "https://www.yna.co.kr/rss/politics.xml",
            "https://www.yna.co.kr/rss/news.xml",
        ],
    },
    {
        "code": "IN", "name": "인도", "region": "asia", "lat": 22.8000, "lng": 80.2000, "lang": "en",
        "home_re": r"\b(india|indian|modi|delhi|new\s+delhi|mumbai|parliament|lok\s+sabha|rajya\s+sabha|rbi|supreme\s+court|rupee|isro|bjp|congress)\b",
        "feeds": [
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://indianexpress.com/section/india/feed/",
        ],
    },
    {
        "code": "FR", "name": "프랑스", "region": "europe", "lat": 47.0800, "lng": 2.4500, "lang": "fr",
        "home_re": r"\b(france|fran[çc]ais|paris|macron|gouvernement|assembl[ée]e|s[ée]nat|ministre|budget|retraite|gr[èe]ve|ue\b|europe)\b",
        "feeds": [
            "https://www.francetvinfo.fr/france.rss",
            "https://www.lemonde.fr/politique/rss_full.xml",
        ],
    },
    {
        "code": "GB", "name": "영국", "region": "europe", "lat": 52.6000, "lng": -1.8000, "lang": "en",
        "home_re": r"\b(uk|britain|british|london|england|scotland|wales|starmer|parliament|commons|lords|nhs|treasury|boe|bank\s+of\s+england|downing\s+street)\b",
        "feeds": [
            "https://feeds.bbci.co.uk/news/uk/rss.xml",
            "https://www.theguardian.com/uk-news/rss",
        ],
    },
    {
        "code": "DE", "name": "독일", "region": "europe", "lat": 51.1657, "lng": 10.4515, "lang": "de",
        "home_re": r"\b(deutschland|german|germany|berlin|bundestag|bundesrat|bundesregierung|kanzler|merz|scholz|spd|cdu|afd|wirtschaft|haushalt)\b",
        "feeds": [
            "https://www.tagesschau.de/inland/index~rss2.xml",
            "https://www.spiegel.de/politik/deutschland/index.rss",
        ],
    },
    {
        "code": "BR", "name": "브라질", "region": "south_america", "lat": -15.7801, "lng": -47.9292, "lang": "pt",
        "home_re": r"\b(brasil|brazil|bras[íi]lia|lula|stf|congresso|c[âa]mara|senado|governo|banco\s+central|real|economia|s[ãa]o\s+paulo|rio)\b",
        "feeds": [
            "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml",
            "https://g1.globo.com/rss/g1/",
        ],
    },
    {
        "code": "AR", "name": "아르헨티나", "region": "south_america", "lat": -32.2000, "lng": -63.5000, "lang": "es",
        "home_re": r"\b(argentin[ao]|buenos\s+aires|milei|congreso|senado|diputados|caputo|peso|bcra|presupuesto|gobierno|rigi|inflaci[óo]n)\b",
        "feeds": [
            "https://www.lanacion.com.ar/arc/outboundfeeds/rss/category/politica/?outputType=xml",
            "https://www.lanacion.com.ar/arc/outboundfeeds/rss/category/economia/?outputType=xml",
        ],
    },
    {
        "code": "ZA", "name": "남아프리카 공화국", "region": "africa", "lat": -29.0000, "lng": 24.0000, "lang": "en",
        "home_re": r"\b(south\s+africa|ramaphosa|pretoria|cape\s+town|johannesburg|anc|da\b|eskom|rand|parliament|treasury|sarb)\b",
        "feeds": [
            "https://www.dailymaverick.co.za/dmrss/",
        ],
    },
    {
        "code": "NG", "name": "나이지리아", "region": "africa", "lat": 9.8500, "lng": 8.0000, "lang": "en",
        "home_re": r"\b(nigeria|nigerian|abuja|lagos|tinubu|cbn|naira|senate|reps|nnpc|fg\b|federal\s+government|kano|atiku|peter\s+obi)\b",
        "feeds": [
            "https://www.channelstv.com/feed/",
            "https://www.premiumtimesng.com/feed",
        ],
    },
    {
        "code": "EG", "name": "이집트", "region": "africa", "lat": 26.8206, "lng": 30.8025, "lang": "en",
        "home_re": r"\b(egypt|egyptian|cairo|sisi|madbouly|suez|cbe|pound|parliament|ministry|imf|red\s+sea|alexandria)\b",
        "feeds": [
            "https://www.dailynewsegypt.com/feed/",
        ],
    },
    {
        "code": "AU", "name": "오스트레일리아", "region": "oceania", "lat": -23.2000, "lng": 134.0000, "lang": "en",
        "home_re": r"\b(australia|australian|canberra|sydney|melbourne|albanese|rba|treasurer|parliament|queensland|victoria|nsw|tasmania)\b",
        "feeds": [
            "https://www.abc.net.au/news/feed/51120/rss.xml",
            "https://www.theguardian.com/australia-news/rss",
        ],
    },
]

FOREIGN_CONFLICT_CHECK_RE = re.compile(
    r"(?:\b(?:serbia|serbian|ukraine|ukrainian|russia|russian|gaza|hamas|israel|israeli|syria|syrian|yemen|sudan|myanmar|iran|iranian|north\s+korea|kuwait|iraq)\b|"
    r"쿠웨이트|이라크|이란|이스라엘|가자|우크라이나|러시아|시리아|예멘|수단|미얀마|"
    r"\(\s*(?:요하네스버그|카이로|베이징|모스크바|파리|런던|워싱턴|도쿄)\s*=)",
    re.IGNORECASE,
)

PROMO_TITLE_REGEX = re.compile(
    r"("
    r"\bwelcome\s+to\b|\bnewsletter\b|\bmorning\s+briefing\b|\bevening\s+briefing\b|\bdaily\s+briefing\b|\bweekly\s+roundup\b|"
    r"\bsign\s*up\s*(for|to)\b|\bsubscribe\s*(now|today|to)\b|\bpodcast\b|\bepisode\s+#?\d+\b|\blisten\s+now\b|"
    r"\bdeal(s)?\s+of\s+the\b|\bbest\s+deals?\b|\bpromo\s+code\b|\bcoupon\b|\bdiscount\b|\bgift\s+guide\b|"
    r"\bwhere\s+to\s+buy\b|\bworth\s+buying\b|\bprice\s+drop\b|\breview\s*:|\bhands-on\b|\bunboxing\b|"
    r"\bhow\s+to\s+(watch|stream|check|find|apply|renew|get|fix|use)\b|\bwhere\s+to\s+watch\b|"
    r"\bhoroscope\b|\bzodiac\b|\blottery\b|\bcrossword\b|\bsuper\s*quiz\b|\bwordle\b|\bquiz\s*:|\bsponsored\b|\badvertorial\b|"
    r"\bcasino\b|\bgambling\b|\bbetting\b|\bslot\s*game\b|\bjackpot\b|\bregister\s*(?:and|&)?\s*login\b|"
    r"\bsign\s*up\s*(?:and|&)?\s*login\b|\blogin\s*guide\b|\bdownload\s*apk\b|\bscmp\s*plus\b|"
    r"카지노|바카라|슬롯\s*게임|토토\s*사이트|가입\s*방법|로그인\s*가이드|먹튀|심층\s*분석|검토\s*연도|"
    r"^preview\s*:|^watch\s+live\s*:|^\[?now\s+streaming\]?|【配信中】|"
    r"뉴스레터|환영합니다|구독\s*안내|팟캐스트|특가|최저가|할인\s*코드|운세|슈퍼퀴즈|정답\s*공개|\[부고\]|\[인사\]|\[동정\]"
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


TRIVIAL_HOTSPOT_REGEX = re.compile(
    r"("
    r"cake\s*show|케이크\s*쇼|flower\s*show|artistic\s+wonders|"
    r"dog\s*bit|pit\s*bull|犬に手|ピットブル|かまれ|개에\s*손을|핏불|"
    r"pet\s+adoption|recipe|food\s+festival|wedding|celebrity|horoscope|"
    r"crossword|sudoku|quiz|best\s+restaurants|travel\s+tips|fashion\s+week|"
    r"box\s+office|movie\s+review|water\s+price|prix\s+de\s+l['’]eau|"
    r"hotel\s+occupancy|호텔\s*점유율|annual\s+pass|연간\s*패스|"
    r"dtc\s+bus|bus\s+(?:crash|accident|safety)|speed\s+governor|road\s+safety|"
    r"버스\s*사고|속도\s*조절기|foster\s+child|enfant\s+plac[ée]|gens\s+du\s+voyage|"
    r"traveler\s+community|위탁\s*아동|노면\s*동결|왕따|기온|추위|"
    r"frost\s+warning|snow\s+advisory|boxing\s+day|christmas\s+shopping|"
    r"\bsanta\b|gift\s+return|scmp\s+plus|아자|あざ|"
    r"deer\s+antler|antlers?|사슴뿔|police\s+bust|wildlife\s+seizure|"
    r"burglary|shoplifting|stray\s+dog|local\s+theft|"
    r"투쟁동력|보수\s*분열|전직\s*국회의원|당권|공천|"
    r"joanne\s+young|call\s+out\s+abuse|학대를\s*지적|domestic\s+abuse\s+case|"
    r"karnataka|bengaluru|tamil\s+nadu|kerala|chennai|pune|"
    r"women['’]s\s+quota.*delimitation|여성의\s*보호구역|"
    r"new\s+caledonia|nouvelle-cal[ée]donie|뉴칼레도니아|overseas\s+territory|outre-mer|"
    r"\banmat\b|reestructura|administrative\s+reorg|구조\s*조정.*이름을\s*변경|rename\s+agency|"
    r"\bopinion\b|\bop-ed\b|\beditorial\b|\bcolumn\b|\bcommentary\b|was\s+never\s+ours\s+to\s+keep|"
    r"사설|칼럼|광화문에서|고양이\s*눈|그\s*영화\s*이\s*대사|글로벌\s*현장을\s*가다|"
    r"ploemeur|morbihan|grandes\s+mar[ée]es|emport[ée]s?\s+par\s+les\s+vagues|promeneurs?\s+meur|drowning|swept\s+away|익사|파도에\s*휩쓸|"
    r"mar-a-lago|festivus|secret\s+santa|inside\s+trump|christmas\s+working\s+vacation|most\s+festive\s+home|yule\s+lads|merry\s+christmas|"
    r"\[book\]|답정너|터너의\s*600억|바질\s*한번|화요일\s*오늘.*몇시|a\s+qu[ée]\s+hora\s+es\s+la\s+cadena|"
    r"god\s+forbid|pastor|sermon|tunde\s+bakare|—\s*[A-Z][a-z]+\s+[A-Z][a-z]+\s*$|하나님은.*금하셨|설교|목사.*경고"
    r")",
    re.IGNORECASE,
)

AR_SPAIN_NOISE_REGEX = re.compile(
    r"(grande-marlaska|loter[íi]a\s+de\s+navidad|el\s+gordo|pedro\s+s[áa]nchez|"
    r"la\s+moncloa|zarzuela|san\s+raimundo|españa|madrid|barcelona|"
    r"sorteo\s+extraordinario|navidad\s+en\s+españa|regalo\s+online|devoluci[óo]n)",
    re.IGNORECASE,
)


def are_titles_near_duplicate(t1, t2, desc1="", desc2=""):
    """동일 사건 중복 기사 판별 (속보/종합 접두 제거 + 핵심 고유명사 클러스터 + 제목/요약 토큰 중첩)."""
    def _strip_prefix(s):
        out = clean_text(s)
        out = re.sub(r"^\s*(?:\[(?:속보|종합|단독|상보|1보|2보|포토|영상)\]\s*|\((?:속보|종합|상보|1보|2보)\)\s*|BREAKING\s*:\s*|LIVE\s*:\s*|EN\s+VIVO\s*:\s*)+", "", out, flags=re.I)
        out = re.sub(r"\s*\((?:종합|상보|1보|2보)\)\s*$", "", out)
        return out.lower()
    _STOP = {
        "the", "and", "for", "with", "from", "that", "this", "says", "after", "over",
        "into", "will", "about", "more", "new", "year", "2026", "2027", "종합", "속보",
        "대통령", "정부", "장관", "의원", "임명", "발표", "논의", "관련", "대한", "위해",
        "있는", "없는", "했다", "된다", "것으로", "라고", "하며", "에서", "으로", "까지",
        "만의", "만에", "열려", "개최", "성사", "추진", "이어", "전국", "확산", "결의",
        "규탄", "학생", "대학", "대학생", "10년",
    }
    def _toks(s):
        return {w for w in re.findall(r"[가-힣]{2,}|[a-z0-9]{3,}", _strip_prefix(s)) if w not in _STOP}
    s1, s2 = _toks(t1), _toks(t2)
    if not s1 or not s2:
        return False
    inter = s1 & s2
    union = s1 | s2
    if len(inter) >= 1 and any(k in inter for k in ("특검보", "홍용호", "kessaci", "조작기소")):
        return True
    p1, p2 = _strip_prefix(t1), _strip_prefix(t2)
    if (("서강대" in p1 and "서강대" in p2) and any(k in p1 for k in ("총회", "학생총회")) and any(k in p2 for k in ("총회", "학생총회"))):
        return True
    if ("조희대" in (p1 + " " + desc1) and "조희대" in (p2 + " " + desc2) and "탄핵" in (p1 + " " + desc1) and "탄핵" in (p2 + " " + desc2)):
        return True
    if len(inter) >= 2 and any(k in inter for k in ("insoumise", "ecologistes", "총회", "학생총회")):
        return True
    if (len(inter) / len(union)) >= 0.38 or (len(inter) >= 2 and len(inter) / min(len(s1), len(s2)) >= 0.50):
        return True
    if desc1 and desc2:
        d1 = _toks(desc1[:120])
        d2 = _toks(desc2[:120])
        if len(d1 & d2) >= 4:
            return True
    return False

MAJOR_HOTSPOT_REGEX = re.compile(
    r"("
    r"government|president|prime\s*minister|parliament|congress|senate|court|"
    r"economy|inflation|bank|rate|trade|tariff|summit|treaty|defense|military|"
    r"climate|energy|election|budget|policy|crisis|disaster|quake|ai\b|"
    r"semiconductor|nuclear|diplomacy|minister|"
    r"국회|정부|대통령|경제|금리|외교|안보|법안|예산|선거|"
    r"首相|政府|国会|経済|日銀|外交|防衛|法案|予算|"
    r"gouvernement|macron|assemblée|économie|grève|europe|"
    r"modi|rbi|supreme\s+court"
    r")",
    re.IGNORECASE,
)


def is_clean_hotspot_title(title, desc=""):
    t = clean_text(title)
    if len(t) < 16:
        return False
    # 항목 4: 문장이 끊긴 티저 제목(일본어 조사 'は/が/を/の/に/で/と' 또는 말줄임표 '…' 끝) 제외!
    if re.search(r"(?:の結果は|[はがをのにでとへも]|…|\.{3}|결과는|향방은)\s*$", t):
        return False
    combined = f"{t} {clean_text(desc)[:200]}"
    if PROMO_TITLE_REGEX.search(combined) or TRIVIAL_HOTSPOT_REGEX.search(combined):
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
    out = unicodedata.normalize("NFKC", clean_text(translated))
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
    out = re.sub(r"애들레이드\s*흙", "애들레이드 구장", out)
    out = re.sub(r"목걸이\s*로터리", "네클리스 로터리", out)
    out = re.sub(r"관동(?=\s*(?:고신|남부|북부|지방|평야|지역|권|일대))", "간토", out)
    out = re.sub(r"(?:쉐빈|시빈)\s*엘[-\s]?(?:콤|쿰)|(?:Shebin|Shibin)\s+El[-\s]?K(?:o|ou|u)m", "쉐빈 엘쿰", out, flags=re.I)
    for pat, repl in [
        (r"(?<![A-Za-z])David\s+Lisnard(?![A-Za-z])|데이비드\s*리스나르", "다비드 리스나르"),
        (r"(?<![A-Za-z])Bilger(?![A-Za-z])", "빌거"),
        (r"(?<![A-Za-z])Kl[üu]ssendorf(?![A-Za-z])", "클뤼센도르프"),
        (r"(?<![A-Za-z])Jordan\s+Bardella(?![A-Za-z])", "조르당 바르델라"),
        (r"(?<![A-Za-z])Breitscheidplatz(?![A-Za-z])", "브라이트샤이트 광장"),
        (r"(?<![A-Za-z])Black\s+Caps(?![A-Za-z])", "블랙캡스"),
        (r"(?<![A-Za-z])Liam\s+Paro(?![A-Za-z])", "리암 파로"),
        (r"(?<![A-Za-z])Devin\s+Haney(?![A-Za-z])", "데빈 헤이니"),
        (r"(?<![A-Za-z])Alex\s+Carey(?![A-Za-z])", "알렉스 캐리"),
        (r"(?<![A-Za-z])Mitchell\s+Starc(?![A-Za-z])", "미첼 스타크"),
        (r"(?<![A-Za-z])Dezi\s+Freeman(?![A-Za-z])", "데지 프리먼"),
        (r"(?<![A-Za-z])Susan\s+Sziborra-Seidlitz(?![A-Za-z])", "수잔 치보라-자이들리츠"),
        (r"(?<![A-Za-z])Rahul\s+Gandhi(?![A-Za-z])", "라훌 간디"),
        (r"(?<![A-Za-z])Akhilesh\s+Yadav(?![A-Za-z])", "아킬레시 야다브"),
        (r"(?<![A-Za-z])Seine-Saint-Denis(?![A-Za-z])", "센생드니"),
        (r"(?<![A-Za-z])Gregor\s+Gysi(?![A-Za-z])", "그레고어 기지"),
        (r"(?<![A-Za-z])Paran[áa](?![A-Za-z])", "파라나"),
        (r"(?<![A-Za-z])Deltan\s+Dall?agnol(?![A-Za-z])", "델탕 달라뇰"),
        (r"(?<![A-Za-z])Woolworths(?![A-Za-z])", "울워스"),
        (r"(?<![A-Za-z])Intisar\s+El-?Sisi(?![A-Za-z])", "인티사르 엘시시"),
        (r"(?<![A-Za-z])EgyptAir(?![A-Za-z])", "이집트항공"),
        (r"(?<![A-Za-z])Roger\s+Chudeau(?![A-Za-z])", "로제 쉬도"),
        (r"(?<![A-Za-z])JD\s+Vance(?![A-Za-z])", "JD 밴스"),
        (r"(?<![A-Za-z])Nilgiris(?![A-Za-z])", "닐기리스"),
    ]:
        out = re.sub(pat, repl, out, flags=re.I)
    # 항목 5 (2026-12-21): 직역·오역 교정 (육상자위대, 노숙인, 붉은귀거북, 5인 일가족)
    out = re.sub(r"육자\s*3위", "육상자위대 소위", out)
    out = re.sub(r"육자대원", "육상자위대원", out)
    out = re.sub(r"육상막료장", "육상자위대 막료장", out)
    out = re.sub(r"거친\s*침목\s*경로", "노숙인 지원 경로", out)
    out = re.sub(r"거친\s*침목", "노숙인", out)
    out = re.sub(r"빨간귀\s*미끄럼거북", "붉은귀거북", out)
    out = re.sub(r"5[·.]15\s*일가족", "5인 일가족", out)
    # 항목 4 (2026-12-21-r3): 일본·프랑스·호주·튀르키예 오역·한자 미번역·국명 통일
    out = re.sub(r"상수\s*삭감", "의원 정수 삭감", out)
    out = re.sub(r"의회\s*조사위원회\s*\(\s*의회\s*조사위원회\s*\(\s*백조\s*위원회\s*\)\s*\)", "의회 조사위원회(백조위원회)", out)
    out = re.sub(r"(?<!의회 조사위원회\()백조\s*위원회", "의회 조사위원회(백조위원회)", out)
    out = re.sub(r"텔레\s*아침", "TV 아사히", out)
    if re.search(r"엘리베이터|ascenseur|elevator", orig_l + " " + out):
        out = re.sub(r"항공기\s*문", "엘리베이터 문", out)
    if re.search(r"type\s*004|항공모함|슈퍼캐리어|carrier|catapult|전자기", orig_l + " " + out):
        out = re.sub(r"전자기\s*투석기", "전자기 사출기(캐터펄트)", out)
        out = re.sub(r"(?<!전자기\s)(?<!전자기)투석기", "사출기(캐터펄트)", out)
    if re.search(r"palace|charles|king|burnham|브리핑|왕실", orig_l + " " + out):
        out = re.sub(r"반\s*궁전", "반(反)왕실", out)
    if country_code == "GB" or re.search(r"no\.?\s*10|downing|starmer|lords", orig_l + " " + out):
        out = re.sub(r"10번\s*의원", "영국 총리실(다우닝가 10번지)", out)
    if re.search(r"rough\s*sleeper|homeless|노숙", orig_l + " " + out):
        out = re.sub(r"수면\s*장애자", "노숙인", out)
    if re.search(r"midterm|g\.?o\.?p|트럼프|trump|선거|공화당|민주당", orig_l + " " + out):
        out = re.sub(r"중기\s*손실", "중간선거 손실", out)
    if re.search(r"지진|quake|tremor|\bvan\b", orig_l + " " + out):
        out = re.sub(r"밴을\s*덮쳤", "반(Van) 지역을 덮쳤", out)
    out = re.sub(r"즉석\s*선거", "조기 총선", out)
    out = re.sub(r"비밀언어", "비밀 언어", out)
    out = out.replace("藏内勇夫前", "구라우치 이사오 전").replace("藏内前", "구라우치 전")
    out = re.sub(r"([가-힣A-Za-z])\s*前(?=\s*(?:의장|총리|대통령|장관|의원|지사|대표|시장))", r"\1 전", out)
    out = out.replace("議員", "의원").replace("知事", "지사").replace("首相", "총리").replace("議長", "의장")
    if re.search(r"[가-힣]", out):
        for hj_comp, hg_comp in (
            ("中企", "중소기업"), ("大企", "대기업"), ("與野", "여야"), ("韓美", "한미"),
            ("韓日", "한일"), ("美中", "미중"), ("北韓", "북한"), ("靑瓦臺", "청와대"),
            ("特檢", "특검"), ("國會", "국회"), ("政界", "정계"), ("財界", "재계"),
        ):
            out = out.replace(hj_comp, hg_comp)
        for hj, hg in (
            ("崔", "최"), ("金", "김"), ("李", "이"), ("朴", "박"),
            ("尹", "윤"), ("文", "문"), ("韓", "한"), ("鄭", "정"),
            ("安", "안"), ("洪", "홍"), ("吳", "오"), ("趙", "조"),
            ("曺", "조"), ("盧", "노"), ("柳", "유"), ("林", "임"),
            ("羅", "나"), ("劉", "유"), ("姜", "강"), ("徐", "서"),
            ("宋", "송"), ("權", "권"), ("黃", "황"), ("張", "장"),
            ("全", "전"), ("沈", "심"), ("禹", "우"), ("秋", "추"),
            ("朱", "주"), ("美", "미"), ("中", "중"), ("日", "일"),
            ("北", "북"), ("英", "영"), ("獨", "독"), ("佛", "불"),
            ("露", "러"), ("與", "여"), ("野", "야"), ("靑", "청"),
            ("黨", "당"), ("檢", "검찰"), ("警", "경찰"), ("軍", "군"),
            ("前", "전"), ("現", "현"),
        ):
            if hj == "野":
                out = re.sub(r"野(?=[….\s,·\)]|$)", "야당", out)
            elif hj == "與":
                out = re.sub(r"與(?=[….\s,·\)]|$)", "여당", out)
            out = out.replace(hj, hg)
    # Round 14 (2026-12-22): 일본어·나이지리아·홍콩 통화 번역 QA
    out = re.sub(r"무수한\s*아자", "수많은 멍(타박상)", out)
    out = re.sub(r"아자는\s*격투", "멍은 격투", out)
    out = re.sub(r"([가-힣\s])아자(가|는|를|도)(?=\s*(?:격투|발견|남|생겼|있었|입었))", r"\1멍\2", out)
    out = re.sub(r"^케사\s+", "오늘 아침 ", out)
    out = out.replace("클레카", "신용카드")
    out = re.sub(r"이바라키\s*다이부속\s*소", "이바라키대 부속 초등학교", out)
    if country_code == "NG" or re.search(r"\b(peter\s+obi|tinubu|atiku|nigeria)\b", orig_l):
        out = re.sub(r"(?<![A-Za-z])Peter\s+Obi(?![A-Za-z])", "피터 오비", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Tinubu(?![A-Za-z])", "티누부", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Atiku(?![A-Za-z])", "아티쿠", out, flags=re.I)
        out = re.sub(r"오비\s*후보\s*방문을\s*폭도가\s*막자", "폭도가 오비 후보의 방문을 막자", out)
    if (country_code == "HK" or re.search(r"hk\$|\bhkd\b|hong\s+kong|hang\s+seng|홍콩|항셍|港元|港幣", orig_l + " " + out)) and not re.search(r"\b(rmb|cny|renminbi|yuan)\b|인민폐|人民币", orig_l):
        out = re.sub(r"(\d[\d,.]*)\s*위안", r"\1 홍콩달러(HK$)", out)
    if country_code == "BT" or re.search(r"\bbhutan\b|thimphu|paro\b|\bNu\.?\s*\d", orig_l, re.I):
        out = re.sub(r"콩고민주공화국\s*\(\s*DRC\s*\)", "부탄 국세·관세청(DRC)", out)
        out = re.sub(r"\bNu\.?\s*(\d[\d,.]*)\s*billion\b", r"\g<1>0억 눌트럼(Nu.)", out, flags=re.I)
        out = re.sub(r"(\d[\d,.]*(?:억|만|천|백)?)\s*개(?=\s*(?:업그레이드|투자|규모|예산|지원|지출|공사|사업))", r"\1 눌트럼(Nu.)", out)
    if country_code == "AR" or re.search(r"banco\s+naci[óo]n|d[óo]lar\s+blue|방코\s*나시온|파란색\s*달러", orig_l + " " + out, re.I):
        out = re.sub(r"파란색\s*달러", "블루 달러(비공식 환율)", out)
        if re.search(r"cotiza|banco\s+naci[óo]n|d[óo]lar\s+blue|paralelo|oficial|방코\s*나시온|블루\s*달러|공식\s*통화|환율", orig_l + " " + out, re.I):
            out = re.sub(r"(?<!미화\s)(\d[\d,.]*)\s*달러(?=\s*(?:로|에|에서|까지|선|대|를|을|\s|$))", r"\1페소(ARS)", out)
    if country_code == "HK" or re.search(r"\babby\s+choi\b|최애비|애비\s*초이", orig_l + " " + out, re.I):
        out = re.sub(r"(?:애비\s*초이|최애비|Abby\s+Choi(?:\s+Tin-?fung)?)", "\uE004", out, flags=re.I)
        for _ in range(6):
            out = re.sub(r"\uE004\s*\(\s*\uE004\s*\)", "\uE004", out)
        out = out.replace("\uE004", "애비 초이")
    # Round 16 (2026-12-22): 세관·카르멜·밀레이·주총리 조사·준설·하 지구·AI 리얼리티·아이슬란드 고유명사
    if re.search(r"green\s+channel|customs|duty-free|공항|면세|세관", orig_l + " " + out, re.I):
        out = re.sub(r"친환경\s*채널", "그린 채널(면세 통로)", out)
    out = out.replace("가르멜", "카르멜")
    if country_code == "AR" or re.search(r"\b(milei|anmat|malvinas)\b|마일리|밀레이", orig_l + " " + out, re.I):
        out = re.sub(r"마일리의\s*경영", "밀레이 정권", out)
        out = re.sub(r"마일리", "밀레이", out)
        out = re.sub(r"(?<![A-Za-z])Milei(?![A-Za-z])", "밀레이", out, flags=re.I)
        out = re.sub(r"(?<!\()(?<![A-Za-z])Anmat(?![A-Za-z])(?!\))", "아르헨티나 의약품·식품청(ANMAT)", out, flags=re.I)
        out = re.sub(r"(?<![A-Za-z])Malvinas(?![A-Za-z])", "말비나스(포클랜드)", out, flags=re.I)
    out = out.replace("주총리은", "주총리는").replace("주총리을", "주총리를").replace("주총리이", "주총리가")
    if re.search(r"dredg|silt|river|port|harbour|canal|하천|항만|토사", orig_l + " " + out, re.I):
        out = re.sub(r"미사\s*제거", "준설(퇴적물 제거)", out)
    if country_code == "BT" or re.search(r"\bhaa\b", orig_l, re.I):
        out = re.sub(r"(?<![가-힣])하아(?=[,\s의에서])", "하(Haa) 지구", out)
        out = re.sub(r"\bHaa\s*지구", "하(Haa) 지구", out, flags=re.I)
        out = out.replace("교육구", "지구")
    out = re.sub(r"AI가\s*모두를\s*플레이합니다", "AI가 모든 출연진을 연기합니다", out)
    out = re.sub(r"(?<![A-Za-z])Laufey(?![A-Za-z])", "라우페이", out, flags=re.I)
    out = re.sub(r"(?<!\()Hvalfjörður(?!\))", "흐발피외르뒤르(Hvalfjörður)", out, flags=re.I)
    if re.search(r"[가-힣]", out):
        out = re.sub(r"\([\u4E00-\u9FFF\uF900-\uFAFF]+\)", "", out)
    out = re.sub(r"\.{2,}", "…", out)
    # 튀르키예 국명 표기 일원화 (투르키예/터키/Türkiye -> 튀르키예, 인명 Ahmet Türk 보호)
    out = re.sub(r"투르키예|T[üu]rkiye", "튀르키예", out, flags=re.I)
    out = re.sub(r"터키\s*리라", "튀르키예 리라", out)
    out = re.sub(r"터키\s*키프로스", "북키프로스(튀르키예계)", out)
    out = re.sub(r"(?<![가-힣])터키(?=(?:[-·]|의|는|가|에|에서|를|을|와|과|정부|군|의회|대통령|외무|국방|경찰|경제|중앙은행|항공|해협|지진|내각|\s|$))", "튀르키예", out)
    out = re.sub(r"아흐메트\s*튀르키예", "아흐메트 터크", out)
    # 항목 5 (2026-12-20-r7): 직역·미설명 관용 표현 교정
    if country_code == "GB" or re.search(r"\b(downing|starmer|king|lord|uk|britain|british|london)\b", orig_l):
        out = re.sub(r"(?<![A-Za-z0-9])No\.?\s*10(?![A-Za-z0-9])", "영국 총리실(다우닝가 10번지)", out)
    out = re.sub(r"지갑에서\s+([가-힣A-Za-z0-9\s]{2,22}?)(을|를)\s*공격", r"\1의 자금줄을 타격", out)
    out = re.sub(r"지갑에서\s*공격", "자금줄을 타격", out)
    out = re.sub(r"미늘을\s*교환했", "날 선 공방을 주고받았", out)
    out = re.sub(r"미늘을\s*교환하고", "날 선 공방을 주고받고", out)
    out = re.sub(r"미늘을\s*교환하며", "날 선 공방을 주고받으며", out)
    out = re.sub(r"미늘을\s*교환한", "날 선 공방을 주고받은", out)
    out = re.sub(r"미늘을\s*교환하", "날 선 공방을 주고받", out)
    out = re.sub(r"미늘을\s*교환", "날 선 공방을 주고받", out)
    out = re.sub(r"박스석에\s*오른", "우위를 점한", out)
    if country_code == "IN" or re.search(r"\b(india|bengal|modi|mine|compensation|district\s+magistrate)\b", orig_l) or re.search(r"보상|서벵골|광산", out):
        out = re.sub(r"(?<![A-Za-z])DM(?=(?:을|를|이|가|의|에|에서)?\s*통해)", "지방행정관(DM)", out)
    out = re.sub(r"\s*독자\s*설명\s*[:：][\s\S]*$", "", out)
    # WordPress 'The post ...' 및 아랍어/RSS 끝 Stray '>' 제거
    out = re.sub(r"\bThe\s+post\s+[\s\S]*?(?:appeared\s+first\s+on[^.]*\.?|$)", " ", out, flags=re.I)
    out = re.sub(r"\s*[<>]+\s*$", "", out)
    out = re.sub(r"([가-힣])(이|가|도|은|는|만)(있|없)(습|었|는|을|어|다|게)", r"\1\2 \3\4", out)
    # Round 17 (2026-12-26): 부탄·홍콩 통화 가드레일, 고유명사 전사, 신규 오역 패턴
    if country_code == "BT" or re.search(r"\b(?:nu\.?|ngultrum)\s*[\d,.]|눌투눔", orig_l + " " + out, re.I):
        out = re.sub(r"눌투눔", "눌트럼(Nu.)", out)
        out = re.sub(r"(\d[\d,.\s]*(?:조|억|만|천|백)?(?:\s*\d[\d,.]*(?:만|천|백)?)?)\s*(?:건|개|원)(?=\s*(?:의|에|을|를|으로|로|에\s*달하는|규모|업그레이드|투자|예산|지원|지출|공사|사업|금융|재정))", r"\g<1> 눌트럼(Nu.)", out)
    if country_code == "HK" or re.search(r"hk\$|\bhkd\b", orig_l, re.I):
        out = re.sub(r"(\d[\d,.]*\s*(?:조|억|만|천|백))\s*홍콩달러\(HK\$\)\s*(\d[\d,.]*\s*(?:억|만|천|백))", r"\1 \2 홍콩달러(HK$)", out)
        out = re.sub(r"(\d[\d,.]*\s*(?:조|억|천|백))\s*홍콩달러\(HK\$\)\s*(만|억|조)", r"\1\2 홍콩달러(HK$)", out)
        out = re.sub(r"(?<!홍콩달러\()HK\$\s*(\d[\d,.]*(?:\s*(?:조|억|만|천|백)+)+|\d[\d,.]*)", r"\g<1> 홍콩달러(HK$)", out, flags=re.I)
        out = re.sub(r"(?<!미화\s)(?<!미\s)(?<!미국\s)(?<!홍콩)(\d[\d,.]*(?:\s*(?:조|억|만|천|백)+)+|\d[\d,.]*)\s*달러(?=\s*\(\s*(?:미화|미\s*달러|US\$))", r"\g<1> 홍콩달러(HK$)", out)
        out = out.replace("홍콩달러(HK$)(미화", "홍콩달러(HK$, 미화")
    out = re.sub(r"Ounianga\s+K[ée]bir", "우니앙가 케비르", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Ploemeur(?![A-Za-z])", "플뢰뫼르", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Morbihan(?![A-Za-z])", "모르비앙", out, flags=re.I)
    out = re.sub(r"Tunde\s+Bakare", "툰데 바카레", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Tunde(?![A-Za-z])", "툰데", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])John\s+Lee(?![A-Za-z])", "존 리", out, flags=re.I)
    out = re.sub(r"(?<![A-Za-z])Fanling(?![A-Za-z])", "판링", out, flags=re.I)
    out = re.sub(r"볼라\s*티누부\s*\(\s*Bola\s*티누부\s*\)", "볼라 티누부", out, flags=re.I)
    if re.search(r"morteros", orig_l, re.I):
        out = re.sub(r"박격포\s*협동조합", "모르테로스 협동조합", out)
    if re.search(r"winter\s+monsoon|한파|홍콩|광둥", orig_l + " " + out, re.I):
        out = re.sub(r"겨울\s*장마", "겨울 계절풍(북동풍)", out)
    if re.search(r"charging\s+pile|ev\b|전기\s*자동차|충전소", orig_l + " " + out, re.I):
        out = re.sub(r"충전\s*파일", "전기차 충전기", out)
    if re.search(r"bandit|zamfara|nigeria|납치|경찰", orig_l + " " + out, re.I):
        out = re.sub(r"도적", "무장 강도단", out)
    out = re.sub(r"(?:로켓추진\s*수류탄\s*\(\s*RPG\s*\)|RPG)\s*(\d+)\s*대", r"대전차로켓(RPG) \g<1>정", out, flags=re.I)
    out = re.sub(r"대전차로켓\(RPG\)\s*(\d+)정와", r"대전차로켓(RPG) \g<1>정과", out)
    out = re.sub(r"女약사", "여성 약사", out)
    out = out.replace("&apos;", "'").replace("&quot;", '"')
    out = re.sub(r"(?:韓|한)리더", "한국 리더", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    out = re.sub(r"\.{2,}", "…", out)
    return out


CC_TO_LANG = {
    "US": "en", "GB": "en", "AU": "en", "CA": "en", "SG": "en", "IN": "en", "KE": "en",
    "NZ": "en", "TR": "en", "SA": "en", "ZA": "en", "HK": "en", "TH": "en", "NG": "en",
    "BT": "en", "IS": "en",
    "JP": "ja", "KR": "ko", "FR": "fr", "DE": "de", "BR": "pt", "EG": "ar", "CN": "en",
    "RU": "en", "ID": "id", "ES": "es", "MX": "es", "AR": "es", "IT": "it",
}

TRANSLATE_METRICS = {
    "google_batch_ok": 0,
    "google_429": 0,
    "gtx_retry_ok": 0,
    "mymemory_ok": 0,
    "lingva_ok": 0,
    "failed": 0,
}


def detect_src_lang(text, country_code=""):
    s = clean_text(text)
    if re.search(r"[\uac00-\ud7af]{2,}", s):
        return "ko"
    if re.search(r"[\u3040-\u30ff]", s):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]{2,}", s) and not re.search(r"[\u3040-\u30ff]", s):
        return "zh-CN"
    if re.search(r"[\u0600-\u06ff]{3,}", s):
        return "ar"
    if re.search(r"[\u0400-\u04ff]{3,}", s):
        return "ru"
    if country_code == "FR" or re.search(r"\b(les|des|une|dans|pour|avec|sur|après|contre)\b", s, re.I):
        return "fr"
    if country_code == "DE" or re.search(r"\b(der|die|das|und|mit|für|von|nicht|über)\b", s, re.I):
        return "de"
    if country_code == "BR" or re.search(r"\b(para|com|pela|pelo|após|sobre|contra|não)\b", s, re.I):
        return "pt"
    if country_code == "ID" and re.search(r"\b(yang|dan|untuk|dari|dengan|pada|dalam|di)\b", s, re.I):
        return "id"
    return CC_TO_LANG.get((country_code or "").upper(), "en")


def is_actually_translated(orig, translated, tl):
    o = clean_text(orig)
    t = clean_text(translated)
    if not o or not t:
        return False
    if re.search(r"MYMEMORY WARNING|QUERY LENGTH LIMIT|INVALID TARGET LANGUAGE", t, re.I):
        return False
    if len(o) >= 20 and len(t) < 5:
        return False
    norm = lambda x: re.sub(r"[\W_]+", "", x.lower())
    if norm(o) == norm(t):
        return False
    if tl == "ko":
        orig_ko = len(re.findall(r"[\uac00-\ud7af]", o)) >= 2
        trans_ko = len(re.findall(r"[\uac00-\ud7af]", t)) >= 2
        return orig_ko or trans_ko
    if tl == "ja":
        orig_ja = bool(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", o))
        trans_ja = bool(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t))
        return orig_ja or trans_ja
    if tl == "en":
        return bool(re.search(r"[A-Za-z]{3,}", t))
    return True


def _translate_mymemory(text, tl, src_lang):
    mm_src = "zh-CN" if src_lang.startswith("zh") else src_lang.split("-")[0]
    mm_tl = "zh-CN" if tl.startswith("zh") else tl.split("-")[0]
    if mm_src == mm_tl:
        return ""
    try:
        r = requests.get(
            "https://api.mymemory.translated.net/get",
            params={"q": text[:460], "langpair": f"{mm_src}|{mm_tl}", "de": "worldmapissue.app@gmail.com"},
            timeout=4.5,
            headers=HEADERS,
        )
        if r.status_code == 200:
            data = r.json()
            if data.get("responseStatus") == 200:
                out = clean_text((data.get("responseData") or {}).get("translatedText", ""))
                if is_actually_translated(text, out, tl):
                    TRANSLATE_METRICS["mymemory_ok"] += 1
                    return out
    except Exception:
        pass
    return ""


def _translate_lingva(text, tl, src_lang):
    lv_src = src_lang.split("-")[0] if src_lang and src_lang != "auto" else "auto"
    lv_tl = tl.split("-")[0]
    if lv_src == lv_tl:
        return ""
    q_enc = urllib.parse.quote(text[:420], safe="")
    for host in ("lingva.thedaviddelta.com",):
        try:
            r = requests.get(f"https://{host}/api/v1/{lv_src}/{lv_tl}/{q_enc}", timeout=3.5, headers=HEADERS)
            if r.status_code == 200:
                out = clean_text((r.json() or {}).get("translation", ""))
                if is_actually_translated(text, out, tl):
                    TRANSLATE_METRICS["lingva_ok"] += 1
                    return out
        except Exception:
            pass
    return ""


def translate_text(text, tl, country_code="", src_lang=""):
    """4-tier verified translator with backoff retry (Google gtx -> dict-chrome-ex -> MyMemory -> Lingva).
    Returns empty string on complete failure so untranslated raw text is NEVER saved as a translation."""
    raw = clean_text(text)
    if not raw:
        return ""
    src = src_lang or detect_src_lang(raw, country_code)
    if src.split("-")[0] == tl.split("-")[0]:
        return post_process_ko(raw, raw, country_code) if tl == "ko" else raw

    # Tier 1 & 2: Google gtx + dict-chrome-ex with backoff retry on 429/5xx
    google_targets = [
        ("https://translate.googleapis.com/translate_a/single", {"client": "gtx", "sl": src, "tl": tl, "dt": "t", "q": raw}, "gtx"),
        ("https://translate.googleapis.com/translate_a/t", {"client": "dict-chrome-ex", "sl": src, "tl": tl, "q": raw}, "t"),
        ("https://clients5.google.com/translate_a/t", {"client": "dict-chrome-ex", "sl": src, "tl": tl, "q": raw}, "t"),
    ]
    for url, params, mode in google_targets:
        for attempt in range(2):
            try:
                r = requests.get(url, params=params, timeout=8, headers=HEADERS)
                if r.status_code == 429:
                    TRANSLATE_METRICS["google_429"] += 1
                    if attempt == 0:
                        time.sleep(1.2 + random.uniform(0.2, 0.6))
                        continue
                    break
                if r.status_code == 200:
                    data = r.json()
                    res = ""
                    if mode == "gtx" and isinstance(data, list) and data and isinstance(data[0], list):
                        res = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0])
                    elif mode == "t" and isinstance(data, list) and data:
                        first = data[0]
                        res = first[0] if isinstance(first, list) else str(first)
                    res = clean_text(res)
                    if is_actually_translated(raw, res, tl):
                        TRANSLATE_METRICS["gtx_retry_ok"] += 1
                        return post_process_ko(res, raw, country_code) if tl == "ko" else res
                    break
            except Exception:
                if attempt == 0:
                    time.sleep(0.6)

    # Tier 3: Independent non-Google fallback (MyMemory)
    mm_out = _translate_mymemory(raw, tl, src)
    if mm_out:
        return post_process_ko(mm_out, raw, country_code) if tl == "ko" else mm_out

    # Tier 4: Independent non-Google fallback (Lingva)
    lv_out = _translate_lingva(raw, tl, src)
    if lv_out:
        return post_process_ko(lv_out, raw, country_code) if tl == "ko" else lv_out

    TRANSLATE_METRICS["failed"] += 1
    return ""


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
                ch_title = clean_text(root.findtext(".//channel/title") or "")
                source_map = {
                    "nytimes.com": "The New York Times",
                    "cbsnews.com": "CBS News",
                    "npr.org": "NPR",
                    "nhk.or.jp": "NHK News",
                    "toyokeizai.net": "Toyo Keizai",
                    "yna.co.kr": "연합뉴스",
                    "francetvinfo.fr": "Franceinfo",
                    "lemonde.fr": "Le Monde",
                    "thehindu.com": "The Hindu",
                    "indianexpress.com": "The Indian Express",
                    "bbci.co.uk": "BBC News",
                    "theguardian.com": "The Guardian",
                    "tagesschau.de": "Tagesschau",
                    "spiegel.de": "Der Spiegel",
                    "abc.net.au": "ABC News Australia",
                    "agenciabrasil.ebc.com.br": "Agência Brasil",
                    "g1.globo.com": "G1 Globo",
                    "lanacion.com.ar": "La Nación",
                    "dailymaverick.co.za": "Daily Maverick",
                    "channelstv.com": "Channels TV",
                    "premiumtimesng.com": "Premium Times",
                    "dailynewsegypt.com": "Daily News Egypt",
                }
                clean_source = next((v for k, v in source_map.items() if k in feed_url), ch_title[:40] or country_cfg["name"])
                items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
                for elem in items[:15]:
                    title_el = elem.find("title")
                    if title_el is None:
                        title_el = elem.find("{http://www.w3.org/2005/Atom}title")
                    desc_el = elem.find("description")
                    if desc_el is None:
                        desc_el = elem.find("{http://www.w3.org/2005/Atom}summary")
                    link_el = elem.find("link")
                    if link_el is None:
                        link_el = elem.find("{http://www.w3.org/2005/Atom}link")
                    pub_el = elem.find("pubDate")
                    if pub_el is None:
                        pub_el = elem.find("{http://www.w3.org/2005/Atom}updated") or elem.find("{http://www.w3.org/2005/Atom}published")
                    title = clean_text(title_el.text if title_el is not None else "")
                    desc = clean_text(desc_el.text if desc_el is not None else "")
                    link = ""
                    if link_el is not None:
                        link = (link_el.text or link_el.attrib.get("href") or "").strip()
                    if link and re.search(r"/(?:opinion|op-ed|editorial|column|commentary|analysis|outremer|regional|lifestyle|culture|books)/", link, re.I):
                        continue
                    if not is_clean_hotspot_title(title, desc):
                        continue
                    pub_dt = parse_rss_pubdate(pub_el.text if pub_el is not None else "")
                    pub_dt = normalize_future_pubdate(pub_dt, country_cfg.get("code", ""), now_utc)
                    if pub_dt and pub_dt > now_utc:
                        pub_dt = now_utc
                    if pub_dt and pub_dt < cutoff:
                        continue
                    combined_hc = f"{title} {desc[:220]}"
                    home_re = country_cfg.get("home_re", "")
                    is_home_topic = bool(home_re and re.search(home_re, combined_hc, re.I))
                    if home_re and not is_home_topic:
                        continue
                    if FOREIGN_CONFLICT_CHECK_RE.search(combined_hc) and country_cfg.get("code") not in ("US", "GB", "FR", "DE"):
                        continue
                    if country_cfg.get("code") == "KR" and re.search(r"\(\s*(?:요하네스버그|카이로|베이징|모스크바|두바이|쿠웨이트|리야드)\s*=|쿠웨이트|이라크\s*무장", combined_hc):
                        continue
                    raw_ts = pub_dt.timestamp() if pub_dt else (now_utc - timedelta(hours=12)).timestamp()
                    age_hours = max(0.0, (now_utc.timestamp() - raw_ts) / 3600.0)
                    recency_score = max(0.0, 40.0 * (1.0 - min(age_hours, 24.0) / 24.0))
                    fresh_bonus = 45.0 if age_hours <= 12.0 else -30.0
                    home_bonus = 25.0 if is_home_topic else -15.0
                    has_rich_desc = bool(desc and len(desc) >= 25 and desc.lower() != title.lower())
                    desc_score = 25.0 if has_rich_desc else 0.0
                    major_score = 45.0 if MAJOR_HOTSPOT_REGEX.search(f"{title} {desc[:200]}") else 0.0
                    total_score = recency_score + fresh_bonus + home_bonus + desc_score + major_score
                    if best is None or total_score > best["score"] or (total_score == best["score"] and raw_ts > best["ts"]):
                        best = {
                            "title": title,
                            "desc": safe_clip_for_translation(desc, 260) if desc and desc.lower() != title.lower() else "",
                            "link": link,
                            "source": clean_source,
                            "ts": raw_ts,
                            "score": total_score,
                            "pubDate": pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else "",
                        }
                break
            except Exception as e:
                print(f"[{country_cfg['code']}] RSS error (attempt {attempt + 1}) on {feed_url}: {e}")
    return best


def normalize_trans_key(text):
    s = clean_text(text).lower()
    s = re.sub(r"[^\w\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", "", s)
    return s[:72]


def _strip_dangling_clip_artifacts(body):
    c = str(body or "").strip()
    # Unmatched opening quotes / brackets near the end
    for op, cl in (("(", ")"), ("[", "]"), ("「", "」"), ("『", "』"), ("“", "”"), ("‘", "’")):
        if c.count(op) > c.count(cl):
            idx = c.rfind(op)
            if idx >= int(len(c) * 0.45):
                c = c[:idx].strip()
    if c.count('"') % 2 == 1:
        idx = c.rfind('"')
        if idx >= int(len(c) * 0.45):
            c = c[:idx].strip()
    for _ in range(3):
        c = re.sub(r"[,;:\-–—(\[{'" + r"‘“「『\s]+$", "", c)
        c = re.sub(r"\s+[A-Za-zÀ-ÖØ-öø-ÿ]$", "", c)
        c = re.sub(r"\s+(?:및|등|또|또는|와|과|의|을|를|은|는|이|가|에|에서|으로|로|and|or|for|of|to|in|the|a|an|with|by|from)$", "", c, flags=re.I)
        c = re.sub(r"[,;:\-–—.…\s]+$", "", c).strip()
    return c


def safe_clip_for_translation(text, max_len=300, is_title=False):
    """문장·단어 중간 하드 슬라이스 방지 (꼬리 잔재 제거 후 완전 문장/단어 경계 + '…' 통일)."""
    s = clean_text(text)
    s = re.sub(r"\.{2,}", "…", s)
    s = re.sub(r"\s*\+\+\+.*$", "", s)
    s = re.sub(r"['’]{2}\s*$", "", s)
    s = re.sub(r"\s*[―—-]\s*[가-힣\s]{2,24}에서\s*$", "", s)
    s = re.sub(r"\s*라이브\s*블로그의\s*모든\s*개발\s*$", "", s)
    s = re.sub(r"\s*(?:leia\s+mais|saiba\s+mais|read\s+more|continue\s+reading|weiterlesen|lire\s+la\s+suite|자세히\s*보기|더\s*읽기)(?:\s*\([^)]*\)?)?\s*$", "", s, flags=re.I).strip()
    if not s:
        return ""
    if is_title and len(s) <= max_len:
        return s

    ko_complete_rx = re.compile(r"(?:습니다|입니다|됩니다|합니다|있습니다|없습니다|했다|됐다|한다|된다|있다|없다|이다|였다|밝혔다|전했다|말했다|예정이다|것이다|전망이다|해요|돼요|ます|です|した)[)\"'”’」』]?$")

    def _trim_complete_sentence(str_val, min_ratio):
        matches = list(re.finditer(r"[.!?。](?=\s|$)", str_val))
        for m in reversed(matches):
            if m.end() < int(len(str_val) * min_ratio):
                break
            pref = str_val[max(0, m.start() - 8):m.start() + 1]
            if re.search(r"\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|Sen|Rep|Gov|No|Inc|Ltd|vs|U\.S|U\.K)\.$", pref, re.I):
                continue
            return str_val[:m.end()].strip()
        return ""

    if len(s) <= max_len:
        if s.endswith("…"):
            body = _strip_dangling_clip_artifacts(s[:-1])
            if re.search(r"[.!?。]$", body):
                return body
            return (body + "…") if body else ""
        if re.search(r"[.!?。]$", s) or ko_complete_rx.search(s):
            return s
        if len(s) >= 16:
            sent = _trim_complete_sentence(s, 0.40)
            if sent:
                return sent
            sp = s.rfind(" ")
            if sp >= int(len(s) * 0.40):
                body = _strip_dangling_clip_artifacts(s[:sp])
                return (body + "…") if body else ""
            punc_idx = max(s.rfind("。"), s.rfind("、"), s.rfind("，"))
            if punc_idx >= int(len(s) * 0.40):
                body = _strip_dangling_clip_artifacts(s[:punc_idx])
                return (body + "…") if body else ""
            body = _strip_dangling_clip_artifacts(s)
            return (body + "…") if body else ""
        return s

    cut = s[:max_len]
    sent = _trim_complete_sentence(cut, 0.40)
    if sent:
        return sent
    sp = cut.rfind(" ")
    if sp >= int(max_len * 0.40):
        body = _strip_dangling_clip_artifacts(cut[:sp])
        return (body + "…") if body else ""
    punc_idx = max(cut.rfind("。"), cut.rfind("、"), cut.rfind("，"))
    if punc_idx >= int(max_len * 0.40):
        body = _strip_dangling_clip_artifacts(cut[:punc_idx])
        return (body + "…") if body else ""
    body = _strip_dangling_clip_artifacts(cut)
    return (body + "…") if body else ""


def compute_source_hash(text, cc=""):
    return hashlib.sha256(f"{cc}:{clean_text(text)}".encode("utf-8")).hexdigest()[:16]


def batch_translate_ko_google(unique_records):
    """Paced batch translator with 429 retry + per-item 4-tier fallback (Google -> MyMemory -> Lingva).
    unique_records: list of (raw_t, cc, norm_k, src_hash). Returns dict norm_k -> ko.
    """
    out_map = {}
    if not unique_records:
        return out_map

    chunks = []
    cur = []
    cur_len = 0
    for rec in unique_records:
        enc_len = len(requests.utils.quote(rec[0])) + 3
        if cur and (cur_len + enc_len > 1200 or len(cur) >= 6):
            chunks.append(cur)
            cur = []
            cur_len = 0
        cur.append(rec)
        cur_len += enc_len
    if cur:
        chunks.append(cur)

    def _translate_chunk(chunk):
        time.sleep(random.uniform(0.10, 0.22))
        translated_list = None
        for host in ("translate.googleapis.com", "clients5.google.com"):
            for attempt in range(2):
                try:
                    params = [("client", "dict-chrome-ex"), ("sl", "auto"), ("tl", "ko")] + [("q", r[0]) for r in chunk]
                    resp = requests.get(f"https://{host}/translate_a/t", params=params, timeout=6, headers=HEADERS)
                    if resp.status_code == 429:
                        TRANSLATE_METRICS["google_429"] += 1
                        if attempt == 0:
                            time.sleep(1.2 + random.uniform(0.2, 0.5))
                            continue
                        break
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
                    if attempt == 0:
                        time.sleep(0.5)
            if translated_list is not None:
                break

        res_pairs = []
        missing_recs = []
        if translated_list and len(translated_list) == len(chunk):
            for rec, tr in zip(chunk, translated_list):
                raw_t, cc, norm_k, _h = rec
                tr_clean = clean_text(tr)
                if is_actually_translated(raw_t, tr_clean, "ko"):
                    TRANSLATE_METRICS["google_batch_ok"] += 1
                    res_pairs.append((norm_k, post_process_ko(tr_clean, raw_t, cc)))
                else:
                    missing_recs.append(rec)
        else:
            missing_recs = list(chunk)

        # 실패·429 청크 항목은 4단계 개별 폴백(gtx 재시도 -> MyMemory -> Lingva)으로 끝까지 복구!
        for raw_t, cc, norm_k, _h in missing_recs:
            fb = translate_text(raw_t, "ko", cc)
            if fb and is_actually_translated(raw_t, fb, "ko"):
                res_pairs.append((norm_k, fb))
        return res_pairs

    with ThreadPoolExecutor(max_workers=3) as ex:
        for pairs in ex.map(_translate_chunk, chunks):
            for k, v in pairs:
                out_map[k] = v
    return out_map


def batch_translate_ko_llm(unique_records, api_key, model_name=DEFAULT_GEMINI_MODEL):
    """Primary batch translator using Gemini Flash (google-genai SDK Interactions API + JSON schema).
    unique_records: list of (raw_t, cc, norm_k, src_hash). Returns dict norm_k -> ko.
    """
    out_map = {}
    if not unique_records or not api_key:
        return out_map
    try:
        from google import genai
    except Exception as e:
        print(f"[pretrans LLM] google-genai import failed ({e}); will fall back to Google Translate.")
        return out_map

    response_schema = {
        "type": "object",
        "properties": {
            "translations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "ko": {"type": "string"},
                    },
                    "required": ["id", "ko"],
                },
            }
        },
        "required": ["translations"],
    }

    batch_size = 20
    chunks = [unique_records[i:i + batch_size] for i in range(0, len(unique_records), batch_size)]

    def _translate_llm_chunk(chunk):
        client = genai.Client(api_key=api_key)
        payload = [{"id": i, "country": rec[1], "text": rec[0]} for i, rec in enumerate(chunk)]
        prompt_text = json.dumps(payload, ensure_ascii=False)
        raw_out = ""
        try:
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(
                    model=model_name,
                    system_instruction=TRANSLATION_GLOSSARY_PROMPT,
                    input=prompt_text,
                    store=False,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema_": response_schema,
                    },
                )
                raw_out = getattr(interaction, "output_text", "") or ""
            else:
                from google.genai import types
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt_text,
                    config=types.GenerateContentConfig(
                        system_instruction=TRANSLATION_GLOSSARY_PROMPT,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=0.1,
                    ),
                )
                raw_out = getattr(resp, "text", "") or ""
        except Exception as e:
            print(f"[pretrans LLM] batch error on {model_name}: {e}")
            return []

        raw_out = raw_out.strip()
        if raw_out.startswith("```"):
            raw_out = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_out, flags=re.S).strip()
        try:
            parsed = json.loads(raw_out)
        except Exception as e:
            print(f"[pretrans LLM] JSON parse error: {e}")
            return []

        rows = parsed.get("translations", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
        res_pairs = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            idx = row.get("id")
            tr = clean_text(row.get("ko", ""))
            if isinstance(idx, int) and 0 <= idx < len(chunk) and tr and re.search(r"[\uac00-\ud7af]{2,}", tr):
                raw_t, cc, norm_k, _h = chunk[idx]
                res_pairs.append((norm_k, post_process_ko(tr, raw_t, cc)))
        return res_pairs

    with ThreadPoolExecutor(max_workers=3) as ex:
        for pairs in ex.map(_translate_llm_chunk, chunks):
            for k, v in pairs:
                out_map[k] = v
    return out_map


def batch_translate_ko(items_with_cc, existing_ko=None, existing_hashes=None, existing_glossary_ver=""):
    """Translate 12-country pre-translated items with SHA-256 hash cache + Gemini Flash LLM + Google Translate fallback.
    Returns (ko_map, hashes_map, stats_dict).
    """
    existing_ko = existing_ko or {}
    existing_hashes = existing_hashes or {}
    reuse_allowed = (existing_glossary_ver == GLOSSARY_VERSION)

    unique = []
    seen = set()
    for raw, cc in items_with_cc:
        t_clean = clean_text(raw)
        if not t_clean or len(t_clean) < 6:
            continue
        if cc == "KR" and len(re.findall(r"[\uac00-\ud7af]", t_clean)) >= 3:
            continue
        k = normalize_trans_key(t_clean)
        if not k or k in seen:
            continue
        seen.add(k)
        t = safe_clip_for_translation(t_clean, 300, is_title=True)
        h = compute_source_hash(t_clean, cc)
        unique.append((t, cc, k, h))

    ko_map = {}
    hashes_map = {}
    to_translate = []
    cache_hits = 0

    for rec in unique:
        raw_t, cc, norm_k, src_hash = rec
        if reuse_allowed and existing_hashes.get(norm_k) == src_hash and existing_ko.get(norm_k):
            cached_val = post_process_ko(existing_ko[norm_k], raw_t, cc)
            if cached_val and re.search(r"[\uac00-\ud7af]{2,}", cached_val):
                ko_map[norm_k] = cached_val
                hashes_map[norm_k] = src_hash
                cache_hits += 1
                continue
        to_translate.append(rec)

    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    llm_count = 0
    fallback_count = 0
    remaining = to_translate

    if api_key and remaining:
        llm_res = batch_translate_ko_llm(remaining, api_key, DEFAULT_GEMINI_MODEL)
        still_missing = []
        for rec in remaining:
            raw_t, cc, norm_k, src_hash = rec
            if norm_k in llm_res:
                ko_map[norm_k] = llm_res[norm_k]
                hashes_map[norm_k] = src_hash
                llm_count += 1
            else:
                still_missing.append(rec)
        remaining = still_missing
        print(f"[pretrans] Gemini LLM ({DEFAULT_GEMINI_MODEL}): translated {llm_count}, remaining for fallback {len(remaining)}")
    elif not api_key and remaining:
        print("[pretrans] GEMINI_API_KEY not set — falling back safely to Google Translate.")

    if remaining:
        google_res = batch_translate_ko_google(remaining)
        for rec in remaining:
            raw_t, cc, norm_k, src_hash = rec
            if norm_k in google_res:
                ko_map[norm_k] = google_res[norm_k]
                hashes_map[norm_k] = src_hash
                fallback_count += 1

    if llm_count > 0 and fallback_count == 0:
        engine = "gemini-llm"
    elif llm_count > 0 and fallback_count > 0:
        engine = "hybrid"
    elif cache_hits > 0 and llm_count == 0 and fallback_count == 0:
        engine = "gemini-cache" if api_key else "cached"
    else:
        engine = "google-fallback"

    stats = {
        "engine": engine,
        "model": DEFAULT_GEMINI_MODEL if api_key else "",
        "cacheHits": cache_hits,
        "llmTranslated": llm_count,
        "googleFallback": fallback_count,
    }
    return ko_map, hashes_map, stats


def batch_translate_en_google(unique_records, existing_en=None):
    """Pre-translate non-English headlines/summaries to English with cache reuse + 429 retry + MyMemory/Lingva fallback."""
    existing_en = existing_en or {}
    out_map = {}
    if not unique_records:
        return out_map
    pending = []
    for rec in unique_records:
        raw_t, cc, norm_k = rec
        prev_val = existing_en.get(norm_k)
        if prev_val and is_actually_translated(raw_t, prev_val, "en"):
            out_map[norm_k] = prev_val
        else:
            pending.append(rec)
    if not pending:
        return out_map

    chunks = []
    cur = []
    cur_len = 0
    for rec in pending:
        enc_len = len(requests.utils.quote(rec[0])) + 3
        if cur and (cur_len + enc_len > 1200 or len(cur) >= 6):
            chunks.append(cur)
            cur = []
            cur_len = 0
        cur.append(rec)
        cur_len += enc_len
    if cur:
        chunks.append(cur)

    def _translate_chunk(chunk):
        time.sleep(random.uniform(0.18, 0.38))
        translated_list = None
        for host in ("translate.googleapis.com", "clients5.google.com"):
            for attempt in range(2):
                try:
                    params = [("client", "dict-chrome-ex"), ("sl", "auto"), ("tl", "en")] + [("q", r[0]) for r in chunk]
                    resp = requests.get(f"https://{host}/translate_a/t", params=params, timeout=8, headers=HEADERS)
                    if resp.status_code == 429:
                        TRANSLATE_METRICS["google_429"] += 1
                        if attempt == 0:
                            time.sleep(1.6 + random.uniform(0.3, 0.8))
                            continue
                        break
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
                    if attempt == 0:
                        time.sleep(0.7)
            if translated_list is not None:
                break

        res_pairs = []
        missing_recs = []
        if translated_list and len(translated_list) == len(chunk):
            for rec, tr in zip(chunk, translated_list):
                raw_t, cc, norm_k = rec
                tr_clean = clean_text(tr)
                if is_actually_translated(raw_t, tr_clean, "en"):
                    TRANSLATE_METRICS["google_batch_ok"] += 1
                    res_pairs.append((norm_k, tr_clean))
                else:
                    missing_recs.append(rec)
        else:
            missing_recs = list(chunk)

        for raw_t, cc, norm_k in missing_recs:
            fb = translate_text(raw_t, "en", cc)
            if fb and is_actually_translated(raw_t, fb, "en"):
                res_pairs.append((norm_k, fb))
        return res_pairs

    with ThreadPoolExecutor(max_workers=3) as ex:
        for pairs in ex.map(_translate_chunk, chunks):
            for k, v in pairs:
                out_map[k] = v
    return out_map


def build_news_translations_cache(now_utc, hotspots_items=None):
    """Pre-translate live RSS headlines & summaries + build unified 20-country authoritative countryArticles snapshot."""
    hotspots_items = hotspots_items or []
    target_countries = [
        "US", "JP", "KR", "FR", "IN", "GB", "DE", "AU", "BR", "EG",
        "SG", "CA", "CN", "HK", "RU", "ID", "TR", "MX", "IT", "SA",
        "ZA", "ES", "NZ", "AR", "TH", "NG", "BT", "IS",
    ]
    non_english_en_countries = {"FR", "DE", "BR", "JP", "KR", "EG", "ID", "RU", "MX", "IT", "ES", "AR"}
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
        names = re.findall(r'"?name"?\s*:\s*[\'"]([^\'"]+)[\'"]', m_gen.group(1))
        if urls:
            feeds_by_cc[cc] = [(u, names[i] if i < len(names) else cc) for i, u in enumerate(urls[:3])]

    cutoff_72h = now_utc - timedelta(hours=72)

    def _fetch_feed(pair):
        cc, feed_url, feed_name = pair
        items_out = []
        headlines_out = []
        try:
            r = requests.get(feed_url, timeout=6, headers=HEADERS)
            if r.status_code != 200:
                return items_out, headlines_out
            root = ET.fromstring(r.content)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for elem in items[:8]:
                t_el = elem.find("title")
                if t_el is None:
                    t_el = elem.find("{http://www.w3.org/2005/Atom}title")
                d_el = elem.find("description")
                if d_el is None or not (d_el.text or "").strip():
                    d_el = elem.find("{http://purl.org/rss/1.0/modules/content/}encoded")
                if d_el is None or not (d_el.text or "").strip():
                    d_el = elem.find("{http://www.w3.org/2005/Atom}summary")
                if d_el is None or not (d_el.text or "").strip():
                    d_el = elem.find("{http://www.w3.org/2005/Atom}content")
                l_el = elem.find("link")
                if l_el is None:
                    l_el = elem.find("{http://www.w3.org/2005/Atom}link")
                p_el = elem.find("pubDate")
                if p_el is None:
                    p_el = elem.find("{http://www.w3.org/2005/Atom}updated") or elem.find("{http://www.w3.org/2005/Atom}published")
                title = clean_text(t_el.text if t_el is not None else "")
                desc = clean_text(d_el.text if d_el is not None else "")
                link = (l_el.text or l_el.attrib.get("href") or "").strip() if l_el is not None else ""
                pub_dt = parse_rss_pubdate(p_el.text if p_el is not None else "")
                pub_dt = normalize_future_pubdate(pub_dt, cc, now_utc)
                if pub_dt and pub_dt > now_utc:
                    pub_dt = now_utc
                if pub_dt and pub_dt < cutoff_72h:
                    continue
                pub_iso = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else ""
                if not title or len(title) < 8 or PROMO_TITLE_REGEX.search(title):
                    continue
                if cc == "KR" and re.search(r"광화문에서|고양이\s*눈|그\s*영화\s*이\s*대사|글로벌\s*현장을\s*가다|\[Book\]|답정너|터너의\s*600억", title, re.I):
                    continue
                if cc == "AR" and AR_SPAIN_NOISE_REGEX.search(f"{title} {desc[:200]}"):
                    continue
                clipped_desc = ""
                if desc and len(desc) >= 16 and desc.lower() != title.lower():
                    clipped_desc = safe_clip_for_translation(desc, 220)
                items_out.append((title, cc))
                if clipped_desc:
                    items_out.append((clipped_desc, cc))
                headlines_out.append({
                    "cc": cc,
                    "o": title[:200],
                    "k": normalize_trans_key(title),
                    "desc": clipped_desc,
                    "dk": normalize_trans_key(clipped_desc) if clipped_desc else "",
                    "link": link,
                    "s": feed_name,
                    "d": pub_iso,
                    "ts": pub_dt.timestamp() if pub_dt else 0,
                })
        except Exception as e:
            print(f"[pretrans {cc}] RSS error on {feed_url}: {e}")
        return items_out, headlines_out

    feed_pairs = [(cc, u, fn) for cc, pairs in feeds_by_cc.items() for (u, fn) in pairs]
    collected = []
    raw_headlines = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res_list, hl_list in ex.map(_fetch_feed, feed_pairs):
            collected.extend(res_list)
            raw_headlines.extend(hl_list)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(base_dir, "news_translations.json")
    hashes_path = os.path.join(base_dir, "news_translations_hashes.json")
    prev_ko, prev_en, prev_hashes, prev_glossary = {}, {}, {}, ""
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                prev_data = json.load(f)
            prev_ko = prev_data.get("ko", {}) if isinstance(prev_data, dict) else {}
            prev_en = prev_data.get("en", {}) if isinstance(prev_data, dict) else {}
            prev_hashes = prev_data.get("hashes", {}) if isinstance(prev_data, dict) else {}
            prev_glossary = prev_data.get("glossaryVersion", "") if isinstance(prev_data, dict) else ""
        except Exception:
            pass
    if os.path.exists(hashes_path):
        try:
            with open(hashes_path, "r", encoding="utf-8") as f:
                h_data = json.load(f)
            if isinstance(h_data, dict):
                prev_hashes = h_data.get("hashes", prev_hashes)
                prev_glossary = h_data.get("glossaryVersion", prev_glossary)
        except Exception:
            pass

    ko_map, hashes_map, stats = batch_translate_ko(
        collected,
        existing_ko=prev_ko,
        existing_hashes=prev_hashes,
        existing_glossary_ver=prev_glossary,
    )
    # 항목 1: 롤링 캐시 보존 (rss2json 1~3시간 캐시 지연 기사까지 커버 + 429 회차에서 기존 번역본 소실 원천 차단!)
    if prev_glossary == GLOSSARY_VERSION and prev_ko:
        merged_ko = dict(ko_map)
        merged_hashes = dict(hashes_map)
        for pk, pv in prev_ko.items():
            if pk not in merged_ko and len(merged_ko) < 1600 and isinstance(pv, str) and re.search(r"[\uac00-\ud7af]{2,}", pv):
                merged_ko[pk] = re.sub(r"\.{2,}", "…", pv)
                if pk in prev_hashes:
                    merged_hashes[pk] = prev_hashes[pk]
        ko_map = merged_ko
        hashes_map = merged_hashes
    ko_map = {k: re.sub(r"\.{2,}", "…", str(v)) for k, v in ko_map.items()}

    if len(ko_map) < 20:
        print(f"Warning: only pre-translated {len(ko_map)} entries; keeping existing news_translations.json if present.")
        return

    # 항목 1: 영어 UI에서도 프랑스·독일·일본·한국·브라질·이집트·인도네시아·러시아 패널 0건 번역 방지용 사전번역(en) 생성 + 롤링 캐시 유지!
    en_records = []
    seen_en_k = set()
    for raw_t, cc in collected:
        if cc not in non_english_en_countries:
            continue
        t = clean_text(raw_t)
        if not t or len(t) < 8:
            continue
        if cc in ("RU", "ID") and not re.search(r"[\u0400-\u04ff]", t) and re.search(r"\b(the|and|with|for|from|says|that|after|over)\b", t, re.I):
            continue
        nk = normalize_trans_key(t)
        if not nk or nk in seen_en_k:
            continue
        seen_en_k.add(nk)
        en_records.append((t, cc, nk))
    en_map = batch_translate_en_google(en_records, existing_en=prev_en)
    if prev_en:
        for pk, pv in prev_en.items():
            if pk not in en_map and len(en_map) < 700 and isinstance(pv, str) and re.search(r"[A-Za-z]{3,}", pv):
                en_map[pk] = pv
    en_map = {k: re.sub(r"\.{2,}", "…", str(v)) for k, v in en_map.items()}
    print(f"[pretrans-en] Pre-translated {len(en_map)} English entries for non-English countries.")
    print(f"[translate-metrics] {TRANSLATE_METRICS}")

    # 항목 1 & 2 & 4: 핫이슈 5선 + 20개국 패널 단일 스냅샷(countryArticles) 생성 — 번역 고정 & 핫이슈-패널 100% 일치!
    hs_by_cc = {str(h.get("code", "")).upper(): h for h in hotspots_items if h and h.get("code")}
    hl_by_cc = {}
    for hl in raw_headlines:
        hl_by_cc.setdefault(hl["cc"], []).append(hl)

    country_articles = {}
    for cc in target_countries:
        rows = []
        seen_keys = set()
        seen_links = set()

        # 1) 핫이슈 국가면 핫이슈 기사를 최상단(1번)에 고정 배치해 핫이슈-패널 100% 일치 보장!
        hs = hs_by_cc.get(cc)
        if hs and (hs.get("origTitle") or hs.get("title")):
            hs_orig = hs.get("origTitle") or hs.get("title")
            hs_ko = hs.get("titleKo") or (hs_orig if cc == "KR" else ko_map.get(normalize_trans_key(hs_orig), ""))
            hs_en = hs.get("title") or en_map.get(normalize_trans_key(hs_orig), hs_orig)
            hs_desc = hs.get("description") or ""
            hs_desc_ko = hs.get("descriptionKo") or (hs_desc if cc == "KR" else (ko_map.get(normalize_trans_key(hs_desc), "") if hs_desc else ""))
            hs_desc_en = hs.get("descriptionEn") or (en_map.get(normalize_trans_key(hs_desc), hs_desc) if hs_desc else "")
            if hs_desc_ko:
                hs_desc_ko = safe_clip_for_translation(post_process_ko(hs_desc_ko, hs_desc, cc), 96)
            rows.append({
                "title": hs_orig,
                "titleKo": post_process_ko(hs_ko, hs_orig, cc) if hs_ko else "",
                "titleEn": hs_en,
                "desc": hs_desc,
                "descKo": hs_desc_ko,
                "descEn": safe_clip_for_translation(hs_desc_en, 96) if hs_desc_en else "",
                "link": hs.get("link", ""),
                "source": hs.get("source", cc),
                "pubDate": hs.get("pubDate", ""),
                "isHotspot": True,
            })
            seen_keys.add(normalize_trans_key(hs_orig))
            if hs_ko:
                seen_keys.add(normalize_trans_key(hs_ko))
            if hs.get("link"):
                seen_links.add(hs["link"])

        # 2) 요약 보유 기사 우선 + 최신순 정렬로 5건 채우기
        cands = hl_by_cc.get(cc, [])
        cands.sort(key=lambda x: (1 if x.get("desc") else 0, x.get("ts", 0)), reverse=True)
        for hl in cands:
            if len(rows) >= 5:
                break
            nk = hl["k"]
            if not nk or nk in seen_keys:
                continue
            if hl.get("link") and hl["link"] in seen_links:
                continue
            orig_t = hl["o"]
            orig_d = hl.get("desc", "")
            t_ko = post_process_ko(orig_t, orig_t, cc) if (cc == "KR" and re.search(r"[\uac00-\ud7af]{2,}", orig_t)) else (post_process_ko(ko_map.get(nk, ""), orig_t, cc) if ko_map.get(nk, "") else "")
            if t_ko and normalize_trans_key(t_ko) in seen_keys:
                continue
            if any(are_titles_near_duplicate(orig_t, r["title"], orig_d, r.get("desc", "")) or (t_ko and r.get("titleKo") and are_titles_near_duplicate(t_ko, r["titleKo"], ko_map.get(hl.get("dk", ""), orig_d), r.get("descKo", ""))) for r in rows):
                continue
            t_en = orig_t if cc in ("US", "GB", "AU", "CA", "SG", "IN", "ZA", "SA", "TR", "NZ", "HK", "TH", "NG", "BT", "IS") else en_map.get(nk, orig_t)
            d_ko = ""
            d_en = ""
            if orig_d:
                if cc == "KR" and re.search(r"[\uac00-\ud7af]{2,}", orig_d):
                    d_ko = safe_clip_for_translation(post_process_ko(orig_d, orig_d, cc), 96)
                else:
                    raw_dko = ko_map.get(hl.get("dk", ""), "")
                    if raw_dko:
                        d_ko = safe_clip_for_translation(post_process_ko(raw_dko, orig_d, cc), 96)
                raw_den = orig_d if cc in ("US", "GB", "AU", "CA", "SG", "IN", "ZA", "SA", "TR", "NZ", "HK", "TH", "NG", "BT", "IS") else en_map.get(hl.get("dk", ""), orig_d)
                d_en = safe_clip_for_translation(raw_den, 96) if raw_den else ""
            rows.append({
                "title": orig_t,
                "titleKo": t_ko,
                "titleEn": t_en,
                "desc": orig_d,
                "descKo": d_ko,
                "descEn": d_en,
                "link": hl.get("link", ""),
                "source": hl.get("s", cc),
                "pubDate": hl.get("d", ""),
            })
            seen_keys.add(nk)
            if t_ko:
                seen_keys.add(normalize_trans_key(t_ko))
            if hl.get("link"):
                seen_links.add(hl["link"])
        if rows:
            country_articles[cc] = rows

    # 번역 제목·음역명 즉시 검색을 위한 경량 searchIndex 구축 (최신 최대 300건 — 28개국 countryArticles 전원 + 링크 포함!)
    search_index = []
    seen_si = set()
    for cc, rows in country_articles.items():
        for r in rows:
            nk = normalize_trans_key(r["title"])
            if not nk or nk in seen_si:
                continue
            tr_ko = r.get("titleKo") or ""
            if not tr_ko:
                continue
            seen_si.add(nk)
            search_index.append({
                "cc": cc,
                "t": tr_ko,
                "o": r["title"],
                "s": r["source"],
                "d": r["pubDate"],
                "l": r.get("link", ""),
            })
    for hl in raw_headlines:
        if len(search_index) >= 300:
            break
        nk = hl["k"]
        if not nk or nk in seen_si:
            continue
        tr_ko = ko_map.get(nk, "")
        if tr_ko:
            tr_ko = post_process_ko(tr_ko, hl["o"], hl["cc"])
        else:
            if hl["cc"] == "KR" and re.search(r"[\uac00-\ud7af]{2,}", hl["o"]):
                tr_ko = post_process_ko(hl["o"], hl["o"], hl["cc"])
            else:
                continue
        seen_si.add(nk)
        search_index.append({
            "cc": hl["cc"],
            "t": tr_ko,
            "o": hl["o"],
            "s": hl["s"],
            "d": hl["d"],
            "l": hl.get("link", ""),
        })
    search_index.sort(key=lambda x: x.get("d", ""), reverse=True)
    search_index = search_index[:300]

    # 프론트엔드 전송 경량화: 해시 캐시는 GitHub Actions 전용 별도 파일(news_translations_hashes.json)로 분리!
    payload = {
        "updatedAt": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "engine": stats["engine"],
        "model": stats["model"],
        "glossaryVersion": GLOSSARY_VERSION,
        "count": len(ko_map),
        "enCount": len(en_map),
        "countryCount": len(country_articles),
        "stats": {
            "cacheHits": stats["cacheHits"],
            "llmTranslated": stats["llmTranslated"],
            "googleFallback": stats["googleFallback"],
        },
        "ko": ko_map,
        "en": en_map,
        "countryArticles": country_articles,
        "searchIndex": search_index,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    with open(hashes_path, "w", encoding="utf-8") as f:
        json.dump({"glossaryVersion": GLOSSARY_VERSION, "hashes": hashes_map}, f, ensure_ascii=False, separators=(",", ":"))
    print(
        f"Successfully updated news_translations.json with {len(ko_map)} Korean entries "
        f"(engine={stats['engine']}, cacheHits={stats['cacheHits']}, llm={stats['llmTranslated']}, fallback={stats['googleFallback']})."
    )


def main():
    now_utc = datetime.now(timezone.utc)
    # 5개 핵심 권역(아시아·유럽·북미·중남미·아프리카) 각 1개국 우선 선정!
    raw_cands = []
    for cfg in GLOBAL_RSS_CANDIDATES:
        item = fetch_best_rss_item(cfg, now_utc)
        if not item:
            continue
        raw_cands.append((item.pop("score", 0.0), cfg, item))
    raw_cands.sort(key=lambda x: (x[0], x[2].get("ts", 0)), reverse=True)

    selected = []
    used_cc = set()
    core_regions = ["asia", "europe", "north_america", "south_america", "africa"]
    for reg in core_regions:
        best_for_reg = next(((cfg, item) for _, cfg, item in raw_cands if cfg.get("region") == reg and cfg["code"] not in used_cc), None)
        if best_for_reg:
            selected.append(best_for_reg)
            used_cc.add(best_for_reg[0]["code"])
    if len(selected) < 5:
        for _, cfg, item in raw_cands:
            if len(selected) >= 5:
                break
            if cfg["code"] not in used_cc:
                selected.append((cfg, item))
                used_cc.add(cfg["code"])

    picked = []
    for cfg, item in selected:
        raw_title = item["title"]
        raw_desc = item.get("desc", "")
        lang = cfg["lang"]
        title_en = raw_title if lang == "en" else (translate_text(raw_title, "en", cfg["code"], lang) or raw_title)
        title_ko = post_process_ko(raw_title, raw_title, cfg["code"]) if lang == "ko" else translate_text(raw_title, "ko", cfg["code"], lang)
        title_ja = raw_title if lang == "ja" else translate_text(raw_title, "ja", cfg["code"], lang)
        desc_ko = (post_process_ko(raw_desc, raw_desc, cfg["code"]) if lang == "ko" else translate_text(raw_desc, "ko", cfg["code"], lang)) if raw_desc else ""
        desc_en = (raw_desc if lang == "en" else translate_text(raw_desc, "en", cfg["code"], lang)) if raw_desc else ""
        picked.append({
            "name": cfg["name"],
            "code": cfg["code"],
            "lat": cfg["lat"],
            "lng": cfg["lng"],
            "title": title_en,
            "titleKo": post_process_ko(title_ko, raw_title, cfg["code"]) if title_ko else "",
            "titleJa": title_ja,
            "origTitle": raw_title,
            "description": raw_desc,
            "descriptionKo": post_process_ko(desc_ko, raw_desc, cfg["code"]) if desc_ko else "",
            "descriptionEn": desc_en,
            "link": item.get("link", ""),
            "source": item.get("source", cfg["name"]),
            "pubDate": item["pubDate"],
        })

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
            "criteria": "정렬: 권역 고정순(아시아→유럽→북미→중남미→아프리카) · 각 권역 주요 보도 1건 (2~6시간 주기 · 지방·오피니언·타국 소재 제외)",
            "items": picked[:5],
        }

        out_hs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotspots.json")
        with open(out_hs, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"Successfully updated hotspots.json with {len(payload['items'])} live RSS items at {payload['updatedAt']}.")
    else:
        print(f"Error: only fetched {len(picked)} live items; aborting hotspots.json overwrite so stale timestamp is preserved accurately.")

    build_news_translations_cache(now_utc, hotspots_items=picked[:5])


if __name__ == "__main__":
    main()
