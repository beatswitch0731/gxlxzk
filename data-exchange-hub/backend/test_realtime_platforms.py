"""测试全平台实时抓取"""
import requests, json, time

platforms = ["shde", "bjde", "gzde", "szde", "hzde"]
for code in platforms:
    print(f"\n=== {code} ===")
    t0 = time.perf_counter()
    try:
        resp = requests.post(f"http://localhost:8000/api/realtime/scrape/{code}", timeout=120)
        data = resp.json()
        elapsed = (time.perf_counter() - t0) * 1000
        print(f"状态: {resp.status_code}")
        print(f"平台: {data.get('platform_name', '?')}")
        print(f"发现: {data.get('total', 0)}条")
        print(f"方法: {data.get('method', '?')}")
        print(f"耗时: {data.get('elapsed_ms', 0)}ms (总{elapsed:.0f}ms)")
        print(f"保存DB: {data.get('saved_to_db', 0)}条")
        if data.get("errors"):
            print(f"错误: {data['errors']}")
        if data.get("data"):
            for d in data["data"][:3]:
                print(f"  - {d.get('name', '?')[:50]}")
    except Exception as e:
        print(f"异常: {e}")
