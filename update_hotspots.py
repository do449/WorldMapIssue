import os
import json
import re
import requests
from collections import Counter
from geopy.geocoders import Nominatim

def extract_api_key():
    with open('index.html', 'r', encoding='utf-8') as f:
        content = f.read()
    match = re.search(r"NEWS_API_KEY\s*=\s*'([^']+)'", content)
    if match:
        return match.group(1)
    return None

def main():
    api_key = extract_api_key()
    if not api_key:
        print("API Key not found.")
        return

    url = f"https://newsdata.io/api/1/news?apikey={api_key}&category=top&language=en"
    res = requests.get(url)
    if res.status_code != 200:
        print("Failed to fetch news", res.text)
        return

    data = res.json()
    articles = data.get('results', [])
    
    country_counts = Counter()
    country_to_article = {}
    country_to_single_article = {}

    for article in articles:
        countries = article.get('country')
        title = (article.get('title') or '').strip()
        if not title or not countries or not isinstance(countries, list):
            continue
        valid_countries = [c.lower() for c in countries if c and c.lower() != 'world']
        if not valid_countries:
            continue
        for c_lower in valid_countries:
            country_counts[c_lower] += 1
            if len(valid_countries) == 1 and c_lower not in country_to_single_article:
                country_to_single_article[c_lower] = title
            if c_lower not in country_to_article:
                country_to_article[c_lower] = title

    top_countries = country_counts.most_common(10)
    
    geolocator = Nominatim(user_agent="WorldMapIssue_HotspotsUpdater/2.0")
    
    hotspots = []
    for c_name, count in top_countries:
        if c_name == 'world': continue
        
        try:
            # Geocode the country name with Korean language preference and address details
            location = geolocator.geocode(c_name, language="ko", addressdetails=True, timeout=10)
            if location:
                ko_name = location.address.split(',')[0].strip()
                raw_addr = location.raw.get('address', {}) if hasattr(location, 'raw') else {}
                code = (raw_addr.get('country_code') or '').upper()
                chosen_title = country_to_single_article.get(c_name) or country_to_article[c_name]
                
                hotspots.append({
                    'name': ko_name,
                    'code': code,
                    'lat': location.latitude,
                    'lng': location.longitude,
                    'title': chosen_title
                })
                
                if len(hotspots) == 3:
                    break
        except Exception as e:
            print(f"Error geocoding {c_name}: {e}")

    # Fallback
    if len(hotspots) == 0:
        hotspots = [
            {"lng": 127.7669, "lat": 35.9078, "name": "대한민국", "code": "KR", "title": "South Korea Top News"},
            {"lng": -95.7129, "lat": 37.0902, "name": "미국", "code": "US", "title": "United States Top News"},
            {"lng": 2.2137, "lat": 46.2276, "name": "프랑스", "code": "FR", "title": "France Top News"}
        ]

    with open('hotspots.json', 'w', encoding='utf-8') as f:
        json.dump(hotspots, f, ensure_ascii=False, indent=2)

if __name__ == '__main__':
    main()
