# collect

搜集个人自用的优秀项目。

## 收录项目

### [cmcc_workspace](cmcc_workspace/)

中国移动活动工作台：本地 Flask 工具台，统一账号池（短信登录、凭据加密），套餐余量 / 月度账单 / 已订业务查询，灵犀对话与定时发送，网龄权益、周三充值日、签到有礼、星动日、贵州每月话费券、我的卡券、移动 / 会员权益，平台管理（功能开关、导航排序、网络监听、访问密码、版本更新），ZIP 活动包插件；提供 Windows / Android / Linux / Docker 客户端。

**本仓库新增**：Bark / Server酱 / PushPlus 消息推送模块，见 [推送模块说明](cmcc_workspace/docs/NOTIFICATIONS.md)。

完整功能与使用说明见 [cmcc_workspace/README.md](cmcc_workspace/README.md)。

## 版本发布

- **[v1.0.0](https://github.com/kein02/collect/releases/tag/v1.0.0)**（2026-12-02）：整合 cmcc_workspace 源码快照（660 个文件），新增消息推送模块。
- 全部版本：[Releases](https://github.com/kein02/collect/releases)

## 许可证

- 本仓库：[Apache License 2.0](LICENSE)
- 推送模块：来自 MIT 项目 `yuriyoung997/cmcc-auto-signin`，见 [NOTICE.md](cmcc_workspace/activities/notifications/NOTICE.md)
- cmcc_workspace：源码快照来自 `x-dr/cmcc_workspace`（原仓库已下线），第三方组件声明见 [THIRD_PARTY_NOTICES.md](cmcc_workspace/THIRD_PARTY_NOTICES.md)
