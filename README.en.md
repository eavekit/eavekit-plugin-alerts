<img src="docs/banner.svg" width="100%" alt="Alerts: when something's wrong, speak up first">

# Alerts

[简体中文](README.md) | English

[![Version](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-alerts?label=Version)](https://github.com/eavekit/eavekit-plugin-alerts/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-alerts/check.yml?event=pull_request&label=Tests)](https://github.com/eavekit/eavekit-plugin-alerts/actions/workflows/check.yml)
[![Framework](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-alerts%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=Framework&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-alerts%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![License](https://img.shields.io/github/license/eavekit/eavekit-plugin-alerts?label=License)](LICENSE)

Watches your site for problems and sends alerts, with a daily reminder until they're resolved and a notice when they are.

## What it does

- Checks every minute for problems reported by plugins, shows them in one place and sends notifications.
- Reminders can be paused for a few hours up to 30 days. The problem stays on the list, and you're still told when it's resolved.
- Resolved problems are kept for 90 days, so you can see whether one keeps coming back.
- Checks certificates twice a day and reminds you before they expire.
- If a plugin's check fails, the problems it reported earlier are kept and not treated as resolved. Other plugins aren't affected.
- Available in Simplified Chinese and English.

It doesn't have monitoring charts, and it can't assign problems to people.

## Install and turn on

Requires protocol 0.1 and framework 0.1.32. Supports SQLite, PostgreSQL, MySQL and MariaDB. Creating the plugin takes no arguments.

```bash
pip install vendor/*.whl
```

```python
kit = Kit(Site(), [Alerts()])
```

1. Have the site call `kit.run_tasks(db)` every minute.
2. To get notifications on your phone or by email, the site provides `host.notify`. Without it, problems are only listed on the page.
3. To watch certificates, fill in the settings that start with `alerts_`.

On a site with Plugin Manager, install it from the admin panel and it's ready to use. To add the page yourself:

```js
import alerts from 'eavekit-alerts-web/page.js'
```

Put `alerts(host)` in the `plugins` of `createKit`.

“Active alerts” can go on the home page, in the sidebar, in the notice bar or in a dialog. Choose the place in your site.

To stop using it, remove the plugin from the list and restart. Problems are then no longer listed and no alerts are sent. Nothing else is affected.

## Dependencies

- Required: the site provides `people`, and `host.who_can` decides who is notified.
- Reads: problems come from `monitor.checks(db)`. Each plugin returns `{id: description}`, for example when a backup didn't run or a disk is almost full. An ID starts with the plugin's name, is at most 80 characters long and must never change, because it identifies the same problem over time. If no plugin provides any, only certificates are watched.
- For other plugins: `menu.badge` has the number of active problems, which the site can show on its menu.
- Outside connections: connects to the addresses in the settings to check their certificates. Failing to connect isn't treated as a problem, because some servers can't reach their own public address from inside.

## Settings

| Key | Name | Default | Description |
|---|---|---|---|
| `alerts_sites` | Sites to check certificates for | Empty | Start each with `https://` and separate them with commas. Leave empty to turn this off |
| `alerts_cert_days` | Days to warn before a certificate expires | 14 | 0 to 365 |
| `alerts_subject` | Notification title | New alert | |

## Permissions

| Key | What it allows | Suggested for |
|---|---|---|
| `alerts:read` | View active alerts | Administrators |
| `alerts:quiet` | Pause alert reminders | Administrators |

## API

| Route | Who can call it | What it does |
|---|---|---|
| `GET /alerts` | `alerts:read` | Returns current problems, when each started and until when reminders are paused, in milliseconds |
| `GET /alerts/past` | `alerts:read` | Returns recently resolved problems, up to 50 |
| `POST /alerts/quiet` | `alerts:read` and `alerts:quiet` | Pauses reminders. Takes `key` and a number of `hours`, where 0 turns reminders back on |

## Tables

| Table | What it stores | Personal data |
|---|---|---|
| `trouble` | Current problems, deleted once resolved. The name dates from before this was a plugin | No |
| `alerts_past` | Resolved problems, kept for 90 days | No |

## Disable and remove

The tables are kept after you disable the plugin, and are brought up to date by the first check when you install it again. If you no longer need them, back up first, then drop the `trouble` and `alerts_past` tables.

## Upgrade notes

For what changed in each version, how to upgrade and whether you can roll back, see [CHANGELOG.md](CHANGELOG.md) (Chinese).

## Development

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

[Testing](https://github.com/eavekit/eavekit/blob/main/docs/en/test-a-plugin.md) · [Releasing](https://github.com/eavekit/eavekit/blob/main/docs/release.md) (Chinese)

## License

[Apache-2.0](LICENSE)
