<img src="docs/banner.svg" width="100%" alt="告警：哪里不对，先喊一声">

# 告警

简体中文 | [English](README.en.md)

[![版本](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-alerts?label=%E7%89%88%E6%9C%AC)](https://github.com/eavekit/eavekit-plugin-alerts/releases/latest)
[![测试](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-alerts/check.yml?event=pull_request&label=%E6%B5%8B%E8%AF%95)](https://github.com/eavekit/eavekit-plugin-alerts/actions/workflows/check.yml)
[![框架](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-alerts%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=%E6%A1%86%E6%9E%B6&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-alerts%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![许可证](https://img.shields.io/github/license/eavekit/eavekit-plugin-alerts?label=%E8%AE%B8%E5%8F%AF%E8%AF%81)](LICENSE)

监测站点异常并发送告警，未恢复时每日提醒，恢复后通知。

## 做什么

- 每分钟检查一次各插件报告的问题，集中显示并发送通知。
- 可以暂停提醒几小时到 30 天，期间问题仍然列出，恢复后照常通知。
- 已恢复的问题保留 90 天，便于查看是否反复出现。
- 每半天检查一次证书，到期前提醒。
- 某个插件检查出错时，保留它之前报告的问题，不视为已恢复，其他插件不受影响。
- 界面支持简体中文和英文。

不支持：监控图表、按人分派。

## 安装和开关

需要协议 0.1、框架 0.1.32，支持 SQLite、PostgreSQL、MySQL 和 MariaDB，创建插件时无需参数。

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Alerts()])
```

1. 站点每分钟调用一次 `kit.run_tasks(db)`。
2. 需要通知到手机或邮箱时，站点提供 `host.notify`；没有则只在页面中列出。
3. 需要监测证书时，填写 `alerts_` 开头的设置。

安装了插件管理的站点，在后台安装后即可使用。自行接入页面时：

```js
import alerts from 'eavekit-alerts-web/page.js'
```

将 `alerts(host)` 放进 `createKit` 的 `plugins`。

“待处理告警”可放在首页、侧边栏、提示条和弹窗，位置在站点中调整。

停用：从清单中移除插件，然后重启。停用后不再列出问题和发送告警，其他功能不受影响。

## 依赖

- 必需：站点提供 `people`，通过 `host.who_can` 确定通知对象。
- 读取：从 `monitor.checks(db)` 获取问题，各插件返回 `{编号: 说明}`，例如备份未运行、硬盘将满。编号以插件名开头，最长 80 个字符，并且必须保持不变，用于识别同一个问题。没有插件提供时只监测证书。
- 提供给其他插件：在 `menu.badge` 中提供待处理的问题数量，站点可显示在菜单上。
- 外部连接：连接设置中填写的网址以检查证书。无法连接时不视为问题，因为部分服务器无法从内部访问自己的公网地址。

## 设置

| 键 | 名称 | 默认 | 说明 |
|---|---|---|---|
| `alerts_sites` | 监测证书的网址 | 空 | 以 `https://` 开头，多个用逗号分隔；留空则不监测 |
| `alerts_cert_days` | 证书到期前提醒天数 | 14 | 0 到 365 |
| `alerts_subject` | 通知的标题 | 有新告警 | |

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `alerts:read` | 查看待处理告警 | 管理员 |
| `alerts:quiet` | 暂停提醒告警 | 管理员 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /alerts` | `alerts:read` | 返回当前的问题、开始时间和暂停提醒的截止时间，时间单位为毫秒 |
| `GET /alerts/past` | `alerts:read` | 返回最近恢复的问题，最多 50 条 |
| `POST /alerts/quiet` | `alerts:read` 和 `alerts:quiet` | 暂停提醒，传入 `key` 和小时数 `hours`，0 表示恢复提醒 |

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `trouble` | 当前的问题，恢复后删除。沿用成为插件之前的表名 | 没有 |
| `alerts_past` | 已恢复的问题，保留 90 天 | 没有 |

## 停用和移除

停用后数据表保留，重新安装后在第一轮检查时更新。不再使用时，先备份，再删除 `trouble` 和 `alerts_past` 两张表。

## 升级记录

### 0.2.9

各版本的更新内容、升级方法和能否回退，见 [CHANGELOG.md](CHANGELOG.md)。

## 开发

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[测试方法](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [发版方法](https://github.com/eavekit/eavekit/blob/main/docs/release.md)

## 许可证

[Apache-2.0](LICENSE)
