"""Bulanık risk kuralları: her girdi bir kurala uymalı ve sayı arttıkça uyarı kaybolmamalı."""
import pytest
from kokarca.risk import fuzzy_risk, risk_label


def test_kural_boslugu_yok():
    """Hiçbir kural çalışmazsa puan 0 çıkar ve kullanıcıya yanlışlıkla "düşük" denir."""
    bos = [(x, g, t) for x in (0, 7, 12, 18, 25, 60) for g in (0.0, 0.1, 0.3, 0.8, 1.2, 2.5) for t in (5, 15, 18, 23, 30) if fuzzy_risk(x, g, t) < 5]
    assert not bos


@pytest.mark.parametrize("girdi, duzey", [((0, 0.1, 8), "düşük"), ((12, 0.1, 18), "orta"), ((12, 1.1, 23), "yüksek"), ((40, 0.1, 18), "yüksek")])
def test_duzey(girdi, duzey):
    assert risk_label(fuzzy_risk(*girdi)) == duzey
