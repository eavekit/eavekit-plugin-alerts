import shutil
import socket
import ssl
import subprocess
import threading

import pytest
from conftest import Me
from eavekit import Kit, Plugin, check, i18n
from sqlalchemy import text, update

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
    assert round({"disk": "硬盘快满"}) == ["硬盘快满"] and site.sent[0][:2] == ([1], "有新告警")
    assert round({"disk": "硬盘更满了"}) == []
    assert [x["text"] for x in client.get("/alerts").json()["items"]] == ["硬盘更满了"]
    later(site, 25)
    assert round({"disk": "硬盘更满了"}) == ["未恢复：硬盘更满了"]
    assert round({"disk": "硬盘更满了"}) == []
    assert round({}) == ["已恢复：硬盘更满了"]
    assert client.get("/alerts").json() == {"items": []}


def test_half_checked_round_does_not_count(round, kit, site):
    """有一个没查成，它原来报的不当成好了，另外说一声它没查成。"""
    round({"other disk": "硬盘快满"})
    assert round(ZeroDivisionError()) == ["“别的”检查失败，请查看日志"]
    assert round(ZeroDivisionError()) == []
    with site.session() as db:
        assert kit.slot("menu.badge", db, Me(["alerts:read"])) == [("alerts", 2)]
        assert kit.slot("menu.badge", db, Me()) == [("alerts", 0)]
    assert round({}) == ["已恢复：硬盘快满", "已恢复：“别的”检查失败，请查看日志"]


def test_hours_in_the_log(round, client, site, monkeypatch):
    """操作日志里的时长，中文和以前一样，英文跟着存。"""
    said = []
    monkeypatch.setattr(type(site), "audit", lambda self, db, user, action, target="", detail="", *_: said.append((action, str(detail), i18n.local(detail, "en"))), raising=False)
    round({"disk": "硬盘快满"})
    for n in (1, 48):
        assert client.post("/alerts/quiet", json={"key": "disk", "hours": n}).status_code == 200
    assert said == [("alerts.quiet", "1 小时", "1 hour"), ("alerts.quiet", "48 小时", "48 hours")]


def test_quiet_for_a_while(round, kit, site, client):
    round({"disk": "硬盘快满", "mail": "邮件发不出去"})
    assert client.post("/alerts/quiet", json={"key": "disk", "hours": 48}).status_code == 200
    items = {x["key"]: x["quiet"] for x in client.get("/alerts").json()["items"]}
    assert items["disk"] and items["mail"] is None
    with site.session() as db:
        assert kit.slot("menu.badge", db, Me(["alerts:read"])) == [("alerts", 1)]
    later(site, 25)
    assert round({"disk": "硬盘更满了", "mail": "邮件发不出去"}) == ["未恢复：邮件发不出去"]
    client.post("/alerts/quiet", json={"key": "disk", "hours": 0})
    assert round({"disk": "硬盘更满了", "mail": "邮件发不出去"}) == ["未恢复：硬盘更满了"]
    client.post("/alerts/quiet", json={"key": "disk", "hours": 48})
    assert round({"mail": "邮件发不出去"}) == ["已恢复：硬盘更满了"]  # 好了还是说一声
    assert client.post("/alerts/quiet", json={"key": "disk", "hours": 1}).status_code == 404
    assert client.post("/alerts/quiet", json={"key": "mail", "hours": 1}, headers={"x-can": "alerts:read"}).status_code == 403


def test_remembers_what_got_fixed(round, site, client):
    round({"a": "甲"})
    round({"b": "乙"})
    round({})
    got = client.get("/alerts/past").json()["items"]
    assert [x["text"] for x in got] == ["乙", "甲"] and got[0]["ended"] >= got[0]["since"]
    with site.session() as db:
        db.execute(update(store.past).values(ended=1))
        db.commit()
    round({"c": "丙"})
    round({})
    assert [x["text"] for x in client.get("/alerts/past").json()["items"]] == ["丙"]  # 太久的清掉


def test_old_table_goes_on(site):
    """0.1.0 的表直接升上来，里面的问题还在。"""
    with site.session() as db:
        key = site.eng.dialect.identifier_preparer.quote_identifier("key")
        db.execute(text(f"CREATE TABLE trouble ({key} VARCHAR(80) PRIMARY KEY, text VARCHAR(500) NOT NULL, since BIGINT NOT NULL, told BIGINT NOT NULL)"))
        db.execute(text("INSERT INTO trouble VALUES ('disk', '硬盘快满', 1, 1)"))
        db.commit()
    Kit(site, [Alerts()]).prepare()
    with site.session() as db:
        assert service.now(db) == [{"key": "disk", "text": "硬盘快满", "since": 1, "quiet": None}] and service.count(db) == 1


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
        assert service.quiet(db, "x", 1) and service.gone(db) == []


def test_certs(round, site, monkeypatch):
    left, asked = {"ok.example.com": 60, "soon.example.com": 3, "alt.example.com": 5}, []

    def look(host, port):
        asked.append((host, port))
        if host == "gone.example.com":
            raise ConnectionRefusedError
        return left[host]

    monkeypatch.setattr(service, "days_left", look)
    site.stored["alerts_sites"] = "https://ok.example.com, https://soon.example.com/x，https://gone.example.com,http://plain.example.com,https://alt.example.com:8443"
    assert round({}) == ["alt.example.com 的证书将在 5 天后到期", "soon.example.com 的证书将在 3 天后到期"]
    assert len(asked) == 4 and ("alt.example.com", 8443) in asked
    round({})
    assert len(asked) == 4  # 半天才看一次
    site.stored["alerts_cert_days"] = "4"
    assert round({}) == ["已恢复：alt.example.com 的证书将在 5 天后到期"]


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


def test_in_english(round, kit, site, client):
    """存的是中文，另一种语言放在旁边，谁看就给谁哪种。"""
    site.languages = ("zh-CN", "en")
    round(ZeroDivisionError())
    texts = [client.get("/alerts", headers={"accept-language": x}).json()["items"][0]["text"] for x in ("zh-CN", "en")]
    assert texts == ["“别的”检查失败，请查看日志", "The check by 别的 failed. See the log"]
    assert client.post("/alerts/quiet", json={"key": "x", "hours": 1}, headers={"accept-language": "en"}).json()["detail"] == "This alert has already been resolved"
    round({})
    assert client.get("/alerts/past", headers={"accept-language": "en"}).json()["items"][0]["text"] == texts[1]
