from sqlalchemy import BigInteger, Column, MetaData, String, Table

meta = MetaData()
# 表名是做成插件之前就有的，沿用。时间是毫秒
trouble = Table(
    "trouble", meta,
    Column("key", String(80), primary_key=True), Column("text", String(500), nullable=False),
    Column("since", BigInteger, nullable=False), Column("told", BigInteger, nullable=False),
)
