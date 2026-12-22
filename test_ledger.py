from build import build, answers
import pytest


@pytest.fixture(scope="module")
def db():
    return build()


def test_rate_denominators(db):
    assert db.sql(
        "select count(n),count(daytime),sum(n),sum(daytime),countif(n+daytime=0) from users"
    ).fetchall() == [(42000, 42000, 29343, 144383, 4420)]
    free, control, lift = answers(db)[11]["rows"][0]
    assert free == pytest.approx(15754 / 21098)
    assert control == pytest.approx(13589 / 20902)
    assert lift == pytest.approx(14.855, abs=0.0001)


def test_night_charge(db):
    assert db.sql(
        "select round(sum(fixed),2),min(hr),max(hr) from ledger where band='Night'"
    ).fetchall() == [(16 * 56 * 2300, 0, 3)]
    assert db.sql("select sum(fixed) from ledger where band='Day'").fetchall() == [(0,)]


def test_events(db):
    assert db.sql(
        "select count(*),count(distinct order_id),countif(refund>0) from priced"
    ).fetchall() == [(316981, 316981, 10005)]
    assert len(answers(db)) == 12
