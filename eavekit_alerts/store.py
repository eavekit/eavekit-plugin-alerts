from sqlalchemy import BigInteger, Column, Index, Integer, MetaData, String, Table, Text

meta = MetaData()
# 表名是做成插件之前就有的，沿用。时间是毫秒
trouble = Table(
    "trouble", meta,
    Column("key", String(80), primary_key=True), Column("text", String(500), nullable=False),
    Column("since", BigInteger, nullable=False), Column("told", BigInteger, nullable=False),
    Column("quiet", BigInteger),  # 到什么时候之前不再提醒，空的就是照常
    Column("said", Text),  # text 的其他语言，{语言: 文字} 的 JSON。旧版不看
)
past = Table(
    "alerts_past", meta,
    Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True),
    Column("text", String(500), nullable=False),
    Column("since", BigInteger, nullable=False), Column("ended", BigInteger, nullable=False),
    Column("said", Text),
    Index("ix_alerts_past_ended", "ended"),
)
