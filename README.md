<img src="docs/banner.svg" width="100%" alt="告警：哪里不对，先喊一声">

# 告警

替你盯着站点：哪里不对先喊一声，没好的每天再提醒，好了也说一声。

## 做什么

- 每分钟问一遍各插件哪里不对，列在一页上，也发通知。
- 一时处理不了的，先让它安静几小时到 30 天：还列着，不催，好了照样说。
- 好了的留 90 天，能翻回去看是不是老毛病。
- 证书快到期会提前说，每半天看一次。
- 有个插件查的时候出错，它原来报的先留着，不当成“好了”，别的照常。

不做的：监控图表、按人分派。

## 安装和开关

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Alerts()])
```

1. 站点每分钟调一次 `kit.run_tasks(db)`。
2. 要通知到手机或邮箱，站点得有 `host.notify`，没有就只在页面上列出来。
3. 要看证书，填 `alerts_` 开头的设置。

页面用现成的：`import alerts from 'eavekit-alerts-web/page.js'`，把 `alerts(host)` 放进 `createKit` 的 `plugins`。装了插件管理的站点，在后台装上就有。

要协议 0.1，SQLite 或 PostgreSQL 都行，不用参数。

不要它：从清单里去掉，重启。不再列问题，也不发这类通知，别的照常。

## 依赖

- 必须有的：站点提供 `people`，靠 `host.who_can` 找到该通知谁。
- 从公共位置 `monitor.checks(db)` 收问题，各插件返回 `{编号: 说明}`，例如备份没跑、硬盘快满。编号以插件名开头，要一直不变，靠它认出是同一件事，最长 80 个字符。没有插件放时只看证书。
- 给别人用的：往 `menu.badge` 放了有几个要管的问题，站点可以显示在菜单上。
- 会连你填的网址看证书。连不上的不算问题，有的服务器从里面连不到自己的公网地址。

## 设置

| 键 | 名字 | 默认 | 说明 |
|---|---|---|---|
| `alerts_sites` | 看哪些网址的证书 | 空 | 写 `https://` 开头的网址，几个用逗号隔开，空着就不看 |
| `alerts_cert_days` | 证书剩几天开始提醒 | 14 | 0 到 365 |
| `alerts_subject` | 通知的标题 | 有问题要看 | |

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `alerts:read` | 看有哪些问题要处理，也会收到通知 | 管理员 |
| `alerts:quiet` | 让一件事先别提醒，另外要有 `alerts:read` | 管理员 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /alerts` | `alerts:read` | 现在有哪些问题，从什么时候开始的，到什么时候之前不提醒。时间是毫秒 |
| `GET /alerts/past` | `alerts:read` | 最近好了的，最多 50 条 |
| `POST /alerts/quiet` | `alerts:read` 和 `alerts:quiet` | 交 `key` 和 `hours`，这么多小时内不再提醒，写 0 恢复 |

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `trouble` | 现在有的问题，好了就删。沿用做成插件之前的表名 | 没有 |
| `alerts_past` | 好了的问题，留 90 天 | 没有 |

## 停用和移除

去掉插件后表还在，重新装上后第一轮就会更新。不再要了，先备份，再删 `trouble` 和 `alerts_past` 两张表。

## 升级记录

### 0.2.3

后台有现成的告警页，装了插件管理的站点，装上就有。要框架 0.1.10。没有升级步骤，能直接退回 0.2.2。

### 0.2.2

证书提醒的天数只收 0 到 365。设置不合范围的当没填。没有升级步骤，能直接退回 0.2.1。

### 0.2.1

后台能按名字找到它来安装。要框架 0.1.5。没有升级步骤，能直接退回 0.2.0。

### 0.2.0

能让一件事先别提醒，能看最近好了的。多一个权限 `alerts:quiet`，一张表 `alerts_past`，`trouble` 多一列 `quiet`，都由 `kit.prepare()` 自己加上。没有升级步骤，能直接退回 0.1.0。

### 0.1.0

第一版，没有升级步骤。原来就有 `trouble` 表的站点直接接着用。

## 动手改

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[怎么测](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [怎么发版](https://github.com/eavekit/eavekit/blob/main/docs/release.md)
