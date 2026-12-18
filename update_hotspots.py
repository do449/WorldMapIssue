import os
import json
import re
import requests
from datetime import datetime, timezone
from collections import Counter
from geopy.geocoders import Nominatim

DENY_SOURCES = (
    "einpresswire", "prnewswire", "businesswire", "globenewswire",
    "accesswire", "google", "msn", "yahoo", "menafn", "cbnc", "slashgear"
)

def extract_api_key():
    with open('index.html', 'r', encoding='utf-8') as f:
        content = f.read()
    match = re.search(r"NEWS_API_KEY\s*=\s*'([^']+)'", content)
    if match:
        return match.group(1)
    return None

def translate_to_ko(text):
    if not text:
        return ""
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/t",
            params={"client": "dict-chrome-ex", "sl": "auto", "tl": "ko", "q": text},
            timeout=8,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and data:
                first = data[0]
                return first[0] if isinstance(first, list) else str(first)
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
        if not title or not countries or not isinstance(countries, list):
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
    geolocator = Nominatim(user_agent="WorldMapIssue_HotspotsUpdater/3.0")

    hotspots = []
    seen_codes = set()
    for c_name, count in top_countries:
        if c_name == 'world':
            continue
        try:
            location = geolocator.geocode(c_name, language="ko", addressdetails=True, timeout=10)
            if location:
                ko_name = location.address.split(',')[0].strip()
                raw_addr = location.raw.get('address', {}) if hasattr(location, 'raw') else {}
                code = (raw_addr.get('country_code') or '').upper()
                if not code or code in seen_codes:
                    continue
                seen_codes.add(code)
                chosen_title = country_to_single_article.get(c_name) or country_to_article[c_name]
                hotspots.append({
                    'name': ko_name,
                    'code': code,
                    'lat': location.latitude,
                    'lng': location.longitude,
                    'title': chosen_title,
                    'titleKo': translate_to_ko(chosen_title),
                    'mentions': count
                })
                if len(hotspots) == 5:
                    break
        except Exception as e:
            print(f"Error geocoding {c_name}: {e}")

    # Guarantee 5 items for Today's World Top 5
    fallback_pool = [
        {"lng": 126.9780, "lat": 37.5665, "name": "대한민국", "code": "KR", "title": "South Korea National Top Headlines"},
        {"lng": -77.0369, "lat": 38.9072, "name": "미국", "code": "US", "title": "United States National Top Headlines"},
        {"lng": 139.6503, "lat": 35.6762, "name": "일본", "code": "JP", "title": "Japan National Top Headlines"},
        {"lng": 2.3522, "lat": 48.8566, "name": "프랑스", "code": "FR", "title": "France National Top Headlines"},
        {"lng": 77.2090, "lat": 28.6139, "name": "인도", "code": "IN", "title": "India National Top Headlines"}
    ]
    for fb in fallback_pool:
        if len(hotspots) >= 5:
            break
        if fb["code"] not in seen_codes:
            seen_codes.add(fb["code"])
            hotspots.append(fb)

    payload = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "criteria": "Top global headline coverage frequency (updated every 6h via GitHub Actions, press-release wires excluded)",
        "items": hotspots
    }

    with open('hotspots.json', 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

if __name__ == '__main__':
    main()
