"""The profile document in Postgres: one row, a JSONB doc and a version number."""
from psycopg import connect
from psycopg.types.json import Jsonb

SCHEMA = """create table if not exists profile(
  id int primary key default 1, doc jsonb not null, version int not null,
  updated_at timestamptz not null default now(), updated_by text)"""

VISITOR_SCHEMA = """create table if not exists portfolio_visitors(
  browser_id uuid primary key, excluded boolean not null default false)"""


class VersionConflict(Exception):
    """The doc was saved by someone else since the caller read it."""


class PgStore:
    def __init__(self, url: str):
        self.url = url

    def _q(self, sql: str, args=()):
        # opens a connection per call (a few per minute at most); use a pool if traffic grows
        with connect(self.url, connect_timeout=5, autocommit=True) as c:
            c.execute(SCHEMA)
            return c.execute(sql, args).fetchone()

    def seed(self, doc: dict) -> None:
        self._q("insert into profile(id, doc, version) values (1, %s, 1) on conflict do nothing returning 1", (Jsonb(doc),))

    def record_visitor(self, browser_id, excluded: bool) -> None:
        with connect(self.url, connect_timeout=5) as conn:
            conn.execute(VISITOR_SCHEMA)
            conn.execute(
                "insert into portfolio_visitors(browser_id, excluded) values (%s, %s) "
                "on conflict (browser_id) do update set excluded = true "
                "where excluded.excluded and not portfolio_visitors.excluded",
                (browser_id, excluded),
            )

    def visitor_count(self) -> int:
        with connect(self.url, connect_timeout=5) as conn:
            conn.execute(VISITOR_SCHEMA)
            return conn.execute("select count(*) from portfolio_visitors where not excluded").fetchone()[0]

    def version(self) -> int | None:
        row = self._q("select version from profile where id = 1")
        return row[0] if row else None

    def read(self) -> tuple[dict, int] | None:
        row = self._q("select doc, version from profile where id = 1")
        return (row[0], row[1]) if row else None

    def write(self, doc: dict, expected: int, user: str) -> int:
        row = self._q(
            "update profile set doc = %s, version = version + 1, updated_at = now(), updated_by = %s "
            "where id = 1 and version = %s returning version",
            (Jsonb(doc), user, expected),
        )
        if not row:
            raise VersionConflict()
        return row[0]
