"""真正做事的函数：不认识 HTTP，也不提交，由接口或定时任务提交。"""

import logging
import socket
import ssl
import time
from urllib.parse import urlsplit

from sqlalchemy import delete, func, insert, select, update

from .store import past, trouble

log = logging.getLogger("eavekit.alerts")
DAY = 86_400
KEEP = 90  # 好了的留几天


def settle(db, found: dict[str, str], failed: list[str] = ()) -> list[str]:
    """把这一轮查到的 {编号: 说明} 和上一轮比，返回要通知的话：新出现的，一直没好满一天的，已经好了的。
    说过先不提醒的，到时间之前不再催。

    failed 是这一轮没查成的插件，它们原来报的先留着，不当成好了。"""
    old, now, say = {t.key: t for t in db.execute(select(trouble).order_by(trouble.c.since, trouble.c.key))}, _ms(), []
    for key, text in found.items():
        key, text = key[:80], text[:500]
        row = old.pop(key, None)
        if row is None:
            db.execute(insert(trouble).values(key=key, text=text, since=now, told=now))
            say.append(text)
        elif row.told <= now - DAY * 1000 and (row.quiet or 0) <= now:
            db.execute(update(trouble).where(trouble.c.key == key).values(text=text, told=now))
            say.append(f"未恢复：{text}")
        elif row.text != text:
            db.execute(update(trouble).where(trouble.c.key == key).values(text=text))
    for row in old.values():
        if row.key.startswith(tuple(failed)):  # 编号都以插件名开头
            continue
        db.execute(delete(trouble).where(trouble.c.key == row.key))
        db.execute(insert(past).values(text=row.text, since=row.since, ended=now))
        db.execute(delete(past).where(past.c.ended < now - KEEP * DAY * 1000))
        say.append(f"已恢复：{row.text}")
    return say


def _ms() -> int:
    return int(time.time() * 1000)


def count(db) -> int:
    """有几个要管的，说过先不提醒的不算。"""
    return db.scalar(select(func.count()).select_from(trouble).where(func.coalesce(trouble.c.quiet, 0) <= _ms()))


def now(db) -> list[dict]:
    at = _ms()
    return [{"key": t.key, "text": t.text, "since": t.since, "quiet": t.quiet if (t.quiet or 0) > at else None}
            for t in db.execute(select(trouble).order_by(trouble.c.since, trouble.c.key))]


def quiet(db, key: str, hours: int) -> bool:
    """这件事几小时内不再提醒，0 就是恢复提醒。没有这件事返回假。"""
    until = _ms() + hours * 3_600_000 if hours else None
    return db.execute(update(trouble).where(trouble.c.key == key).values(quiet=until)).rowcount == 1


def gone(db, limit: int = 50) -> list[dict]:
    """最近好了的，新的在前。"""
    return [{"text": p.text, "since": p.since, "ended": p.ended} for p in db.execute(select(past).order_by(past.c.ended.desc(), past.c.id.desc()).limit(limit))]


def days_left(host: str, port: int = 443, context: ssl.SSLContext | None = None) -> float:
    """证书还有几天到期。"""
    with socket.create_connection((host, port), timeout=10) as raw, (context or ssl.create_default_context()).wrap_socket(raw, server_hostname=host) as safe:
        return (ssl.cert_time_to_seconds(safe.getpeercert()["notAfter"]) - time.time()) / DAY


class Certs:
    """证书每半天看一次，改了要看的网址就马上看。"""

    def __init__(self):
        self.last, self.asked, self.found = 0.0, None, {}

    def troubles(self, sites: str, days: int) -> dict[str, str]:
        if self.asked != (sites, days) or self.last < time.time() - DAY / 2:
            self.found = self.check(sites, days)
            self.asked, self.last = (sites, days), time.time()
        return dict(self.found)

    @staticmethod
    def check(sites: str, days: int) -> dict[str, str]:
        parts, out = [urlsplit(s.strip()) for s in sites.replace("，", ",").split(",")], {}
        for host, port in sorted({(p.hostname, p.port or 443) for p in parts if p.scheme == "https" and p.hostname}):
            key = f"alerts cert {host}" + (f":{port}" if port != 443 else "")
            try:
                left = days_left(host, port)
            except ssl.SSLCertVerificationError as e:
                out[key] = f"{host} 的证书无效：{e.verify_message}"
            except OSError as e:  # 有的服务器从里面连不到自己的公网地址，不当成问题
                log.info("没查到 %s 的证书：%s", host, type(e).__name__)
            else:
                if left < days:
                    out[key] = f"{host} 的证书将在 {left:.0f} 天后到期"
        return out
