# 消息推送

消息推送是一个可选的活动模块，给本地工具台补上同类项目常见的「异常/测试消息推送」能力。它只在本地运行，不上传账号或业务数据。

## 启用

1. 打开左侧「消息推送」页面。
2. 勾选「启用推送」，按需填写至少一个渠道：
   - **Bark**：完整 HTTPS 地址，例如 `https://api.day.app/你的key`。
   - **Server酱**：SendKey。
   - **PushPlus**：32 位十六进制令牌。
3. 点击「保存设置」，再点「发送测试」确认收到消息。

配置保存在 `%LOCALAPPDATA%\LingxiWorkspace\data\accounts.sqlite3` 的加密活动数据中；页面回显时会脱敏。

## 自动推送

模块启动后会向 Python 根日志器附加一个错误处理器：

- 只处理 `ERROR` 及以上级别的日志；
- 同一类事件按「最小间隔」（默认 600 秒）去重，避免任务异常时刷屏；
- 推送前会脱敏 11 位手机号，以及 URL 中的 `token/key/secret/password` 参数；
- 推送地址只允许公网 HTTPS，拒绝内网/回环地址，防止 SSRF。

手动测试与自动异常推送共用同一份渠道配置。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/notifications/settings` | 读取脱敏后的设置 |
| POST | `/api/notifications/settings` | 保存设置，字段同页面表单 |
| POST | `/api/notifications/test` | 发送一条测试消息 |

所有写操作受本地工具台的 CSRF 与 Origin 校验保护。

## 说明

推送函数按你的要求**直接抄自** MIT 项目 `yuriyoung997/cmcc-auto-signin` 的 `common.py`，放在 `activities/notifications/upstream_notify.py`；原版权声明见同目录 `NOTICE.md`。仅把 `requests` 换成标准库 `urllib` 以免新增依赖，`print` 告警改为日志，其余函数逻辑、注释与变量名保持原样。其他无 LICENSE 的仓库未复制代码。

此模块为可选活动，可在「平台管理」中停用或移除；移除时会同时清理其加密配置。
