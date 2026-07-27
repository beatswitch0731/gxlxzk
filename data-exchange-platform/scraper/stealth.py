"""反爬隐蔽HTTP客户端 —— curl_cffi 驱动，绕过TLS指纹检测"""

import json
import re
import time
from typing import Optional, Dict, Any
from urllib.parse import urljoin


class StealthClient:
    """基于 curl_cffi 的反爬HTTP客户端
    
    策略层级：
    1. TLS指纹伪装 (curl_cffi impersonate)
    2. 浏览器特征头
    3. 自动重试 + 指数退避
    4. Cookie持久化
    """

    def __init__(self, impersonate: str = "chrome124"):
        self._curl_cffi = None
        self._import_curl_cffi()
        self.impersonate = impersonate
        self.session = self._create_session()
        self._cookies: Dict[str, str] = {}

    def _import_curl_cffi(self):
        try:
            from curl_cffi import requests as curl_requests
            self._curl_requests = curl_requests
        except ImportError:
            self._curl_requests = None

    def _create_session(self):
        if self._curl_requests is None:
            return None
        s = self._curl_requests.Session()
        s.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        })
        return s

    def get(self, url: str, headers: Optional[dict] = None, timeout: int = 30, retries: int = 3) -> Optional[str]:
        """GET请求，自动重试"""
        for attempt in range(retries):
            try:
                if self.session is not None:
                    resp = self.session.get(
                        url,
                        headers=headers,
                        impersonate=self.impersonate,
                        timeout=timeout,
                    )
                    return resp.text
                else:
                    # fallback to standard requests
                    import urllib.request
                    req = urllib.request.Request(url, headers=headers or {})
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        return resp.read().decode('utf-8', errors='replace')
            except Exception as e:
                if attempt == retries - 1:
                    return None
                time.sleep(2 ** attempt)

    def post_json(self, url: str, data: dict, headers: Optional[dict] = None, timeout: int = 30) -> Optional[Dict]:
        """POST JSON，返回解析后的dict"""
        h = {"Content-Type": "application/json"}
        if headers:
            h.update(headers)
        for attempt in range(3):
            try:
                if self.session is not None:
                    resp = self.session.post(
                        url,
                        json=data,
                        headers=h,
                        impersonate=self.impersonate,
                        timeout=timeout,
                    )
                    return resp.json()
                else:
                    import urllib.request, json as json_mod
                    req = urllib.request.Request(url, data=json_mod.dumps(data).encode(), headers=h, method='POST')
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        return json_mod.loads(resp.read().decode('utf-8', errors='replace'))
            except Exception as e:
                if attempt == 2:
                    return None
                time.sleep(2 ** attempt)


def extract_next_data(html: str) -> Optional[Dict[str, Any]]:
    """从Next.js SSR页面提取 __NEXT_DATA__"""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            return None
    return None


def extract_nuxt_data(html: str) -> Optional[Dict[str, Any]]:
    """从Nuxt.js SSR页面提取 __NUXT__"""
    m = re.search(r'window\.__NUXT__\s*=\s*({.*?});\s*</script>', html, re.S)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            return None
    return None


def detect_framework(html: str) -> str:
    """检测前端框架：next / nuxt / vue-spa / react-spa / static"""
    if '__NEXT_DATA__' in html:
        return 'next'
    if '__NUXT__' in html:
        return 'nuxt'
    if 'vue' in html.lower() and ('data-v-' in html or 'v-cloak' in html):
        return 'vue-spa'
    if 'react' in html.lower() and ('react-root' in html or '_react' in html or 'data-reactroot' in html):
        return 'react-spa'
    if '<div id="app"' in html or '<div id="root"' in html or '<div id="__next"' in html:
        return 'spa'
    return 'static'
