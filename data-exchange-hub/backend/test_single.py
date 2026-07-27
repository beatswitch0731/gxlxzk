"""测试单个平台实时抓取"""
import requests, sys, time

code = sys.argv[1] if len(sys.argv) > 1 else "szde"
print(f"=== 实时抓取: {code} ===")
t0 = time.perf_counter()
resp = requests.post(f"http://localhost:8000/api/realtime/scrape/{code}", timeout=180)
data = resp.json()
elapsed = (time.perf_counter() - t0) * 1000
print(f"状态: {resp.status_code}")
print(f"平台: {data.get('platform_name', '?')}")
print(f"发现: {data.get('total', 0)}条")
print(f"方法: {data.get('method', '?')}")
print(f"耗时: {data.get('elapsed_ms', 0)}ms (总{elapsed:.0f}ms)")
print(f"保存DB: {data.get('saved_to_db', 0)}条")
if data.get("errors"):
    for e in data["errors"]:
        print(f"错误: {e[:100]}")
if data.get("data"):
    for d in data["data"][:5]:
        print(f"  - {d.get('name', '?')[:50]}")
