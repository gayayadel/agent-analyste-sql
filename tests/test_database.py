import pytest

from agent_sql.database import Database, UnsafeQuery, check_sql


@pytest.fixture(scope="module")
def db():
    return Database(max_rows=5, timeout_s=5)


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE stations",
        "DELETE FROM stations",
        "INSERT INTO stations VALUES (1)",
        "SELECT 1; SELECT 2",
        "COPY stations TO 'fuite.csv'",
        "SET enable_external_access = true",
        "PRAGMA version",
        "ATTACH 'autre.db'",
        "CREATE TABLE t AS SELECT 1",
        "pas du sql",
    ],
)
def test_requetes_refusees(sql):
    with pytest.raises(UnsafeQuery):
        check_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_csv('C:/Windows/win.ini')",
        "SELECT * FROM glob('*')",
        "SELECT * FROM read_text('/etc/passwd')",
    ],
)
def test_pas_d_acces_aux_fichiers_meme_via_select(db, sql):
    with pytest.raises(Exception, match="(?i)permission|disabled|catalog"):
        db.query(sql)


def test_lecture_autorisee_et_tronquee(db):
    res = db.query("WITH s AS (SELECT * FROM stations) SELECT station_id FROM s")
    assert len(res.rows) == 5 and res.truncated
    assert "lignes au total" in res.to_markdown()
