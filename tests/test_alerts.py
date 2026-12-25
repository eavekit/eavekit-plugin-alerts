import shutil
import socket
import ssl
import subprocess
import threading

import pytest
from conftest import Me
from eavekit import Kit, Plugin, check
from sqlalchemy import update

from eavekit_alerts import Alerts, service, store


class Other(Plugin):
    """假的别的插件，found 是它这一轮发现的问题，写成异常就是查的时候出错。"""

    name, title, protocol, version = "other", "别的", "0.1", "0.1.0"
    slots = {"monitor.checks": "tell"}
    found = {}

    def tell(self, db):
        if isinstance(self.found, Exception):
            raise self.found
        return self.found


@pytest.fixture
def kit(site):
    it = Kit(site, [Alerts(), Other()])
    it.prepare()
    it.start()
    yield it
    it.stop()


@pytest.fixture
def round(kit, site):
    """走一轮检查，found 是别的插件发现的。返回这一轮发的通知。"""
    alerts, other = kit.plugins

    def go(found):
        other.found, site.sent = found, []
        with site.session() as db:
            alerts.look(db)
        return [text for _, _, text in site.sent]

    return go


def later(site, hours):
    with site.session() as db:
        db.execute(update(store.trouble).values(told=store.trouble.c.told - hours * 3_600_000))
        db.commit()


def test_new_then_daily_then_fixed(round, site, client):
    assert round({"disk": "硬盘快满"}) == ["硬盘快满"] and site.sent[0][:2] == ([1], "有问题要看")
    assert round({"disk": "硬盘更满了"}) == []
    assert [x["text"] for x in client.get("/alerts").json()["items"]] == ["硬盘更满了"]
    later(site, 25)
    assert round({"disk": "硬盘更满了"}) == ["还没好：硬盘更满了"]
    assert round({"disk": "硬盘更满了"}) == []
    assert round({}) == ["已经好了：硬盘更满了"]
    assert client.get("/alerts").json() == {"items": []}


def test_half_checked_round_does_not_count(round, kit, site):
    """有一个没查成，它原来报的不当成好了，另外说一声它没查成。"""
    round({"other disk": "硬盘快满"})
    assert round(ZeroDivisionError()) == ["“别的”没查成，看看日志"]
    assert round(ZeroDivisionError()) == []
    with site.session() as db:
        assert kit.slot("menu.badge", db, Me()) == [("alerts", 2)]
    assert round({}) == ["已经好了：硬盘快满", "已经好了：“别的”没查成，看看日志"]


def test_long_texts_fit(round):
    long = {"k" * 200: "字" * 900}
    assert len(round(long)[0]) == 500 and round(long) == []


def test_runs_by_itself(kit, site):
    kit.plugins[1].found = {"x": "坏了"}
    with site.session() as db:
        kit.run_tasks(db)
    assert [t for _, _, t in site.sent] == ["坏了"]


@pytest.mark.parametrize("can,status", [(None, 401), ("", 403), ("alerts:read", 200)])
def test_who_may(client, can, status):
    del client.headers["x-can"]
    assert client.get("/alerts", headers={} if can is None else {"x-can": can}).status_code == status


def test_functions_do_not_commit(kit, site):
    with site.session() as db, check.no_commit(db):
        service.settle(db, {"x": "坏了"})
        assert service.count(db) == 1 and service.now(db)[0]["text"] == "坏了"


def test_certs(round, site, monkeypatch):
    left, asked = {"ok.example.com": 60, "soon.example.com": 3, "alt.example.com": 5}, []

    def look(host, port):
        asked.append((host, port))
        if host == "gone.example.com":
            raise ConnectionRefusedError
        return left[host]

    monkeypatch.setattr(service, "days_left", look)
    site.stored["alerts_sites"] = "https://ok.example.com, https://soon.example.com/x，https://gone.example.com,http://plain.example.com,https://alt.example.com:8443"
    assert round({}) == ["alt.example.com 的证书还有 5 天到期", "soon.example.com 的证书还有 3 天到期"]
    assert len(asked) == 4 and ("alt.example.com", 8443) in asked
    round({})
    assert len(asked) == 4  # 半天才看一次
    site.stored["alerts_cert_days"] = "4"
    assert round({}) == ["已经好了：alt.example.com 的证书还有 5 天到期"]


@pytest.mark.skipif(not shutil.which("openssl"), reason="要用 openssl 做一张证书")
def test_reads_a_real_certificate(tmp_path):
    names = ["-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"]
    files = ["-keyout", tmp_path / "k", "-out", tmp_path / "c"]
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "10", *files, *names], check=True, capture_output=True)
    mine = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    mine.load_cert_chain(tmp_path / "c", tmp_path / "k")
    with socket.create_server(("127.0.0.1", 0)) as server:

        def once():
            with mine.wrap_socket(server.accept()[0], server_side=True):
                pass

        threading.Thread(target=once, daemon=True).start()
        assert 9 < service.days_left("localhost", server.getsockname()[1], ssl.create_default_context(cafile=str(tmp_path / "c"))) <= 10
