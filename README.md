# Authentik OpenAI SAML SSO

这个仓库是给 OpenAI / ChatGPT Team 的 Custom SAML SSO 用的 Authentik 模板。

包含：

- 独立 Authentik Docker Compose
- nginx 反代示例
- OpenAI SAML property mappings
- `sso-passthrough-findorcreate` expression policy
- 配置教程和排错记录

## 1. 部署一个独立 Authentik

不要复用旧容器，直接开一个新目录和新数据库，避免影响原来的 SSO。

```bash
mkdir -p /opt/authentik_openai
cd /opt/authentik_openai

cp .env.example .env
openssl rand -hex 32
```

编辑 `.env`：

```env
AUTHENTIK_HOST=https://sso.example.com
PG_PASS=<openssl生成的随机值>
AUTHENTIK_SECRET_KEY=<openssl生成的随机值>
AUTHENTIK_BOOTSTRAP_USERNAME=akadmin
AUTHENTIK_BOOTSTRAP_EMAIL=admin@example.com
AUTHENTIK_BOOTSTRAP_PASSWORD=<你的后台密码>
```

启动：

```bash
docker compose up -d
docker compose ps
```

模板默认只绑定本机端口：

```text
127.0.0.1:9100 -> Authentik HTTP 9000
127.0.0.1:9543 -> Authentik HTTPS 9443
```

## 2. DNS 和 nginx

DNS：

```text
sso.example.com A <server-ip>
```

Cloudflare 可以开代理。nginx 反代到本机 `9100`，示例见：

```text
nginx/authentik.conf.example
```

启用后检查：

```bash
curl -I https://sso.example.com/
```

## 3. OpenAI Custom SAML 页面

OpenAI 后台创建 Custom SAML 时，Step 2 会给三个值：

```text
Service provider metadata URL
Assertion consumer service (ACS) URL
Service provider entity ID
```

在 Authentik 里创建 SAML Provider 时使用：

```text
ACS URL  = OpenAI 的 Assertion consumer service (ACS) URL
Audience = OpenAI 的 Service provider entity ID
Issuer   = authentik
SP Binding = Post
Authorization flow = default-provider-authorization-implicit-consent
Authentication flow = 留空
```

注意：`Authentication flow` 建议留空。自动跑号协议会自己跳
`/if/flow/sso-passthrough/`。如果这里强行指定错的 flow，可能会被踢回默认登录或 access denied。

创建 Application：

```text
Name: ChatGPT
Slug: openai
Provider: 上面创建的 SAML Provider
```

Authentik metadata URL 一般是：

```text
https://sso.example.com/application/saml/openai/metadata/
```

把这个 metadata URL 或下载后的 XML 填回 OpenAI Step 3。

## 4. SAML Attributes

OpenAI Step 4 要求这些 attribute：

```text
id        required
email     required
firstName optional
lastName  optional
```

在 Authentik 创建 SAML Property Mapping：

| Mapping | SAML attribute name | Expression |
| --- | --- | --- |
| OpenAI id | `id` | `property-mappings/openai-id.py` |
| OpenAI email | `email` | `property-mappings/openai-email.py` |
| OpenAI firstName | `firstName` | `property-mappings/openai-firstName.py` |
| OpenAI lastName | `lastName` | `property-mappings/openai-lastName.py` |
| OpenAI NameID | `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress` | `property-mappings/openai-nameid.py` |

`openai-email.py` 和 `openai-nameid.py` 里的 `example.com` 要改成 OpenAI 已验证的 SSO 邮箱域名。

## 5. 免密 passthrough flow

自动跑号需要一个 flow：输入用户名后直接创建/复用用户并登录。

创建 Flow：

```text
Name: SSO Passthrough
Slug: sso-passthrough
Designation: Authentication
```

创建 Prompt：

```text
Field key: username
Label: Username
Type: Text
Required: true
```

创建 Stage：

```text
Prompt Stage
  Name: sso-passthrough-prompt
  Fields: username

User Write Stage
  Name: sso-passthrough-write
  User creation mode: create_when_required
  Create users as inactive: false

User Login Stage
  Name: sso-passthrough-login
```

绑定到 Flow：

```text
order 10: sso-passthrough-prompt
order 20: sso-passthrough-write
order 30: sso-passthrough-login
```

关键 policy：

```text
Name: sso-passthrough-findorcreate
Type: Expression Policy
Code: policies/sso-passthrough-findorcreate.py
```

把这个 policy 绑定到 `sso-passthrough-write` 的 stage binding 上。

这个 policy 的作用：

- 如果 username 已存在，把这个 user 放进 `flow_plan.context["pending_user"]`
- 如果 username 不存在，让 User Write Stage 创建新用户

缺这个 policy 时，已有用户会走不到登录态，executor 最后容易返回：

```text
component = ak-stage-access-denied
```

正常结果应该是：

```text
component = xak-flow-redirect
to = /
```

## 6. OpenAI Step 5 Application Link

OpenAI 这里会给：

```text
Application login URL
Static Relay State
```

OpenAI 不支持 IdP initiated flow。这个步骤可以照填或跳过展示入口，但不要把这里的 URL 当成 ACS URL。

## 7. Step 6 Test Single Sign-On

如果 OpenAI 报：

```text
AcsUrlNotFound
```

优先检查 Authentik SAML Provider 的 ACS URL：

- 必须填 OpenAI Step 2 的 `Assertion consumer service (ACS) URL`
- 不是 Authentik metadata URL
- 不是 Application login URL

如果协议跑号能到 Authentik 但没有登录态：

```bash
curl -k https://sso.example.com/api/v3/core/users/me/
```

未登录通常是 `403`。这时重点检查：

- `sso-passthrough-findorcreate` 是否存在
- policy 是否绑定在 `sso-passthrough-write` stage binding 上
- stage 顺序是否是 prompt -> write -> login
- username 是否是邮箱本地名，比如 `987654321`

## 8. 和注册服务配合

注册服务里配置：

```env
SSO_BASE_URL=https://sso.example.com
SSO_CONNECTION_ID=conn_xxxxxxxxxxxxxxxxxxxxxxxxx
SSO_EMAIL_DOMAIN=example.com
CODEX_SSO_JOIN_TEAM_FIRST=false
```

本地测试：

```bash
SSO_EMAIL_DOMAIN=example.com \
python3 -m gpt_register_lite.test_codex_browser 987654321 \
  --protocol-sso \
  --sso-base-url https://sso.example.com \
  --sso-connection-id conn_xxxxxxxxxxxxxxxxxxxxxxxxx \
  --timeout 150
```

成功时会看到：

```text
[Protocol SSO] RT 到手
```

## 9. 排错记录

### Unexpected token '<'

这是前端期望 JSON，但服务端返回 HTML。常见是 Cloudflare challenge、登录态不完整或跳到了 HTML 登录页。

### nova 和旧域名代码一样但跑不通

不是 Python 代码差异，通常是 Authentik 配置差异：

- 旧环境有 `sso-passthrough-findorcreate`
- 新环境缺这个 policy
- 新环境 provider 的 `authentication_flow` 和旧环境不一致

修法：

1. 补 `sso-passthrough-findorcreate`
2. 绑定到 `sso-passthrough-write`
3. provider 的 `authentication_flow` 先保持空
4. 重新测试 passthrough 后 `/api/v3/core/users/me/` 是否 200

## 10. 查看当前配置

把脚本丢进容器查：

```bash
docker exec -i authentik-server-1 ak shell < scripts/inspect-openai-sso.py
```

它会打印：

- SSO flow
- stage binding 顺序
- expression policy
- SAML provider
- OpenAI property mappings
