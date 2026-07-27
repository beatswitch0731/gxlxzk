import urllib.request
import json

def main():
    # Manual live-server smoke test; not executed during unit-test discovery.
    body = {
    'title': '肝病影像数据集需求',
    'description': '需要1000例肝病CT影像数据用于AI训练',
    'data_type': '影像DICOM',
    'subcategory': '影像',
    'specialty': '肝病',
    'patient_count': 1000,
    'min_price': 10000,
    'max_price': 100000
    }
    req = urllib.request.Request(
        'http://localhost:8081/api/demands',
        data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    resp = urllib.request.urlopen(req)
    print('Create demand:', json.loads(resp.read()))

# Test list demands
    req2 = urllib.request.Request('http://localhost:8081/api/demands')
    resp2 = urllib.request.urlopen(req2)
    print('List demands:', json.loads(resp2.read()))

# Test agent health
    req3 = urllib.request.Request('http://localhost:8081/api/agent/health')
    resp3 = urllib.request.urlopen(req3)
    print('Agent health:', json.loads(resp3.read()))


if __name__ == '__main__':
    main()
