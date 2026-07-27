# Cloudflare 免费域名部署方案

## 推荐结论

当前项目不适合直接整体改写为 Cloudflare Workers：后端包含 FastAPI、SQLite、定时调度、网页抓取和 Playwright 浏览器任务，Workers Free 的 CPU 和运行环境无法原样承载这些任务。

最稳妥的免费首发方案是：

1. FastAPI、调度器、SQLite 和抓取器继续运行在一台常驻主机或 Linux VPS。
2. 使用 **Cloudflare Named Tunnel** 将域名转发到 `http://127.0.0.1:8081`。
3. 使用 **Cloudflare Access** 保护整个站点，避免智能体、抓取按钮、客户跟进和密钥配置接口匿名暴露。
4. Cloudflare 负责 DNS、HTTPS、边缘压缩和静态资源缓存；动态 API 不缓存。

这属于“Cloudflare 接入和保护”，不是把 Python 后端免费托管在 Cloudflare。源主机关机或断网时，网站也会离线。

## 上线前检查

- 域名已接入 Cloudflare DNS。
- 源主机能够 24 小时运行，网站在本机 `http://127.0.0.1:8081/health` 正常。
- Web 服务和 scheduler 分进程运行，避免抓取任务阻塞网站请求。
- `.env` 中设置 `APP_PUBLIC_MODE=1`，公开环境会关闭 `/docs`、`/redoc` 和 `/openapi.json`。
- DeepSeek 密钥仅保存在服务器环境变量中，绝不能放入前端代码或提交到 Git。
- 对曾经在聊天、截图或日志中出现过的 API 密钥先执行轮换。
- 定期备份 `storage/data_exchange.db`、来源快照和询价记录。

## 创建 Named Tunnel

Windows 可先安装 cloudflared：

```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel login
cloudflared tunnel create data-exchange-platform
```

在 `%USERPROFILE%\.cloudflared\config.yml` 创建配置，替换隧道 UUID、凭据路径和域名：

```yaml
tunnel: YOUR_TUNNEL_UUID
credentials-file: C:\Users\YOUR_USER\.cloudflared\YOUR_TUNNEL_UUID.json

ingress:
  - hostname: data.example.com
    service: http://127.0.0.1:8081
    originRequest:
      connectTimeout: 30s
  - service: http_status:404
```

绑定 DNS 并测试：

```powershell
cloudflared tunnel route dns data-exchange-platform data.example.com
cloudflared tunnel run data-exchange-platform
```

验证成功后，再将 cloudflared 注册为 Windows 服务或加入可靠的开机自启。生产环境只使用 Named Tunnel，不使用临时 Quick Tunnel。

## 先建 Access，再开放域名

在 Cloudflare Zero Trust 中创建 Self-hosted Application：

- Application domain：`data.example.com`
- Policy：只允许公司邮箱、指定成员或指定身份提供商
- 对管理和写操作至少要求身份验证
- 开启 Access token validation / Protect with Access

当前系统含有客户跟进写入、抓取触发和智能体调用等业务操作；没有 Access 或应用层认证时，不得公开匿名访问。

## Cloudflare 缓存规则

建议只建立一条静态资源规则：

```text
URI Path starts with /static/
Cache eligibility: Eligible for cache
Edge TTL: 1 day
Browser TTL: Respect existing headers
```

以下路径必须绕过缓存：

```text
/api/*
/health
/agent*
/intelligence*
```

应用已为 `/api/*` 和 `/health` 返回 `Cache-Control: no-store`，为 `/static/*` 返回保守的浏览器 TTL 和 1 天边缘 TTL。

## 环境变量

公开部署至少设置：

```dotenv
APP_PUBLIC_MODE=1
APP_CORS_ORIGINS=https://data.example.com
ENABLE_SCHEDULER=0
```

同域部署时浏览器请求本身不依赖 CORS；`APP_CORS_ORIGINS` 只允许填写可信来源，不要设置为 `*`。scheduler 应由独立进程运行。

## 验收清单

1. `https://data.example.com/health` 返回 200。
2. 未登录用户被 Cloudflare Access 拦截。
3. `/docs`、`/redoc` 和 `/openapi.json` 在公开模式下为 404。
4. 智能体问答、交易所检索和客户跟进创建均能正常工作。
5. `/api/*` 响应为 `Cache-Control: no-store`。
6. `/static/*` 可命中 Cloudflare 缓存，动态检索结果不缓存。
7. 抓取调度在 Web 进程之外运行，重启 Web 不会丢失调度状态。
8. SQLite、快照和询价记录能够从备份恢复。

## 后续真正云化

如果需要源主机关机后网站仍在线，下一阶段应将 FastAPI、scheduler、SQLite/PostgreSQL 和 Playwright 抓取器迁移到常驻 Linux VPS 或容器平台，Cloudflare 继续作为入口。只有在访问量和协作规模明显增长后，才值得拆分为：

- Cloudflare Pages：静态前端；
- Workers：轻量只读 API 或边缘鉴权；
- D1/PostgreSQL：结构化业务数据；
- R2：来源 HTML/PDF 快照；
- 外部 crawler worker：Playwright 和交易所抓取。

抓取器仍需运行在普通服务器或容器中，不能为了迁入 Workers 而牺牲来源覆盖率和页面级证据采集。
