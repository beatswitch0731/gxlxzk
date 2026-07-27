"""调试资讯源HTML结构"""
import requests, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realtime_scraper import AntiScrape, NEWS_SOURCES, KEYWORDS
from bs4 import BeautifulSoup

for code, cfg in NEWS_SOURCES.items():
    print(f"\n=== {cfg['name']} ({code}) ===")
    print(f"URL: {cfg['url']}")
    try:
        headers = AntiScrape.random_headers(referer=cfg["url"].rsplit("/", 2)[0])
        resp = requests.get(cfg["url"], headers=headers, timeout=15, verify=False)
        print(f"Status: {resp.status_code}, Length: {len(resp.text)}")
        resp.encoding = resp.apparent_encoding or "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        all_links = soup.find_all("a", href=True)
        print(f"Total <a> tags: {len(all_links)}")

        matched = []
        for link in all_links:
            text = link.get_text(strip=True)
            if len(text) > 8 and any(kw in text for kw in KEYWORDS):
                matched.append((text[:50], link.get("href", "")[:80]))
        print(f"Keyword-matched links: {len(matched)}")
        for m in matched[:5]:
            print(f"  - {m[0]} | href={m[1]}")

        if not matched:
            print("前10个<a>标签文本:")
            for link in all_links[:10]:
                t = link.get_text(strip=True)
                if t:
                    print(f"  - {t[:50]} | href={link.get('href','')[:60]}")
    except Exception as e:
        print(f"Error: {e}")
