"""测试实时资讯API"""
import requests, json

resp = requests.post("http://localhost:8000/api/realtime/news", timeout=120)
data = resp.json()
print(f"Status: {resp.status_code}")
print(f"Total: {data.get('total', 0)}")
print(f"Saved: {data.get('saved_to_db', 0)}")
print("Details:")
for s in data.get("details", []):
    print(f"  {s['name']}: {s['fetched']}条 - {s.get('error', '成功')}")
print(f"Data count: {len(data.get('data', []))}")
for d in data.get("data", [])[:10]:
    print(f"  - [{d.get('date','')}] {d.get('title','')[:50]} ({d.get('source','')})")
