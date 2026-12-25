"""真正做事的函数：不认识 HTTP，也不提交，由接口或定时任务提交。"""

import logging
import socket
import ssl
import time
from urllib.parse import urlsplit

from sqlalchemy import delete, func, insert, select, update

from .store import trouble

log = logging.getLogger("eavekit.alerts")
DAY = 86_400


def settle(db, found: dict[str, str], failed: list[str] = ()) -> list[str]:
    """把这一轮查到的 {编号: 说明} 和上一轮比，返回要通知的话：新出现的，一直没好满一天的，已经好了的。

    failed 是这一轮没查成的插件，它们原来报的先留着，不当成好了。"""
    old, now, say = {t.key: t for t in db.execute(select(trouble))}, int(time.time() * 1000), []
    for key, text in found.items():
        key, text = key[:80], text[:500]
        row = old.pop(key, None)
        if row is None:
            db.execute(insert(trouble).values(key=key, text=text, since=now, told=now))
            say.append(text)
        elif row.told <= now - DAY * 1000:
            db.execute(update(trouble).where(trouble.c.key == key).values(text=text, told=now))
            say.append(f"还没好：{text}")
        elif row.text != text:
            db.execute(update(trouble).where(trouble.c.key == key).values(text=text))
    for row in old.values():
        if row.key.startswith(tuple(failed)):  # 编号都以插件名开头
            continue
        db.execute(delete(trouble).where(trouble.c.key == row.key))
        say.append(f"已经好了：{row.text}")
    return say


def count(db) -> int:
    return db.scalar(select(func.count()).select_from(trouble))


def now(db) -> list[dict]:
    return [{"text": t.text, "since": t.since} for t in db.execute(select(trouble).order_by(trouble.c.since))]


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
                out[key] = f"{host} 的证书不对：{e.verify_message}"
            except OSError as e:  # 有的服务器从里面连不到自己的公网地址，不当成问题
                log.info("没查到 %s 的证书：%s", host, type(e).__name__)
            else:
                if left < days:
                    out[key] = f"{host} 的证书还有 {left:.0f} 天到期"
        return out
