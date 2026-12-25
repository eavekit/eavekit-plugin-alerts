"""例行检查和告警。别的插件把自己发现的问题放在公共位置 monitor.checks。声明和接线放这里，表在 store.py，做事的函数在 service.py。"""

from eavekit import Permission, Plugin, Refuse, Setting, Task
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from . import service, store


class Quiet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(max_length=80)
    hours: int = Field(ge=0, le=720)


class Alerts(Plugin):
    name = "alerts"
    title = "告警"
    tags = ("通知", "后台")
    protocol = "0.1"
    version = "0.2.6"
    project = "eavekit/eavekit-plugin-alerts"
    needs = ("people",)
    metadata = store.meta
    permissions = (Permission("alerts:read", "看有哪些问题要处理", "告警"), Permission("alerts:quiet", "让一件事先别提醒", "告警"))
    settings = (
        Setting("alerts_sites", "看哪些网址的证书", "", "写 https:// 开头的网址，几个用逗号隔开，空着就不看"),
        Setting("alerts_cert_days", "证书剩几天开始提醒", 14, "0 到 365", least=0, most=365),
        Setting("alerts_subject", "通知的标题", "有问题要看"),
    )
    tasks = (Task("例行检查", "look", 1),)
    slots = {"menu.badge": "badge"}

    def setup(self, kit):
        self.kit, self.certs = kit, service.Certs()

    def start(self):
        self.certs = service.Certs()  # 停了很久再开，证书要重新看

    def look(self, db):
        host = self.kit.host
        host.release(db)  # 看证书要连外面，先把数据库连接还掉
        found = self.certs.troubles(host.setting("alerts_sites"), host.setting("alerts_cert_days"))
        got, failed = self.kit.ask(db, "monitor.checks")
        for _, more in got:
            found |= more
        names = {p.name: p.title or p.name for p in self.kit.plugins}
        found |= {f"alerts check {name}": f"“{names[name]}”没查成，看看日志" for name in failed}
        for text in service.settle(db, found, failed):
            host.notify(db, host.who_can(db, "alerts:read"), "alerts", host.setting("alerts_subject"), text)
        db.commit()

    def badge(self, db, user):
        return service.count(db) if self.kit.host.can(user, "alerts:read") else 0

    def routers(self):
        host = self.kit.host
        api = APIRouter(prefix="/alerts")

        @api.get("")
        def now(me=host.user("alerts:read"), db=host.db()):
            """现在有哪些问题"""
            return {"items": service.now(db)}

        @api.get("/past")
        def past(me=host.user("alerts:read"), db=host.db()):
            """最近好了的，最多 50 条"""
            return {"items": service.gone(db)}

        @api.post("/quiet")
        def quiet(body: Quiet, me=host.user("alerts:read", "alerts:quiet"), db=host.db()):
            """一件事几小时内不再提醒，写 0 恢复"""
            if not service.quiet(db, body.key, body.hours):
                raise Refuse("这件事已经好了", 404)
            host.audit(db, me, "alerts.quiet", body.key, f"{body.hours} 小时")
            db.commit()
            return {"ok": True}

        return [api]
