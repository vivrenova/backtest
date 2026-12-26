from datetime import date
import math
import pytest

from backtest.portfel import Portfel, TypTransakcji, oblicz_prowizje
from backtest.wyjatki import NiewystarczajaceSrodki, NiepoprawneParametryStrategii


def test_konstruktor_odrzuca_niepoprawne_parametry() -> None:
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=0.0)
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=1000.0, prowizja_proc=1.0)
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=1000.0, prowizja_min=-1.0)


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf])
def test_konstruktor_odrzuca_nan_i_inf(bad_value: float) -> None:
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=bad_value)
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=1000.0, prowizja_proc=bad_value)
    with pytest.raises(NiepoprawneParametryStrategii):
        Portfel(gotowka=1000.0, prowizja_min=bad_value)


def test_konstruktor_akceptuje_zerowe_prowizje() -> None:
    p = Portfel(gotowka=1000.0, prowizja_proc=0.0, prowizja_min=0.0)
    p.kup_wszystko(cena=100.0, data=date(2026, 1, 2))
    assert p.akcje == 10
    assert p.gotowka == pytest.approx(0.0, abs=1e-9)
    assert p.historia[-1].prowizja == pytest.approx(0.0)


def test_kup_wszystko_przyklad_10000_99_80() -> None:
    d = date(2026, 1, 2)
    p = Portfel(gotowka=10_000.0)
    n = p.kup_wszystko(cena=99.80, data=d)

    assert n == 99
    assert p.akcje == 99
    assert p.historia[-1].prowizja == pytest.approx(38.53)
    assert p.gotowka == pytest.approx(81.27)


def test_wartosc_po_zakupie_bez_prowizji_wyjscia() -> None:
    p = Portfel(gotowka=10_000.0)
    p.kup_wszystko(cena=99.80, data=date(2026, 1, 2))

    assert p.wartosc(100.0) == pytest.approx(9_981.27)


def test_kup_wszystko_krok_w_gore_po_zaokragleniu_prowizji() -> None:
    p = Portfel(gotowka=15_398.92)
    n = p.kup_wszystko(cena=0.595, data=date(2015, 6, 1))

    assert n == 25_780
    assert p.akcje == 25_780
    assert p.historia[-1].typ == TypTransakcji.KUPNO
    assert p.historia[-1].prowizja == pytest.approx(59.82)
    assert p.gotowka == pytest.approx(0.0, abs=1e-9)


def test_kup_wszystko_krok_w_dol_po_zaokragleniu_prowizji() -> None:
    p = Portfel(gotowka=14_336.65)
    n = p.kup_wszystko(cena=0.8863, data=date(2015, 6, 1))

    assert n == 16_112
    assert p.akcje == 16_112
    assert p.gotowka == pytest.approx(0.8944)


def test_kup_wszystko_zwraca_0_gdy_brak_srodkow_bez_wyjatku() -> None:
    p = Portfel(gotowka=100.0)
    n = p.kup_wszystko(cena=200.0, data=date(2026, 1, 2))

    assert n == 0
    assert p.akcje == 0
    assert p.gotowka == pytest.approx(100.0)
    assert p.historia == []


def test_kup_jawne_ponad_gotowke_rzuca_wyjatek_i_nie_zmienia_stanu() -> None:
    p = Portfel(gotowka=100.0)
    with pytest.raises(NiewystarczajaceSrodki):
        p.kup(n=2, cena=99.80, data=date(2026, 1, 2))

    assert p.akcje == 0
    assert p.gotowka == pytest.approx(100.0)
    assert p.historia == []


def test_sprzedaj_jawne_ponad_pozycje_rzuca_wyjatek() -> None:
    p = Portfel(gotowka=1000.0)
    p.kup(n=1, cena=100.0, data=date(2026, 1, 2))
    with pytest.raises(NiewystarczajaceSrodki):
        p.sprzedaj(n=2, cena=100.0, data=date(2026, 1, 3))


def test_sprzedaj_wszystko_przy_0_akcjach_rzuca_wyjatek() -> None:
    p = Portfel(gotowka=1000.0)
    with pytest.raises(NiewystarczajaceSrodki):
        p.sprzedaj_wszystko(cena=100.0, data=date(2026, 1, 2))


def test_kup_wszystko_i_sprzedaj_wszystko_ta_sama_cena() -> None:
    d1, d2 = date(2026, 1, 2), date(2026, 1, 3)
    p = Portfel(gotowka=10_000.0)

    p.kup_wszystko(cena=99.80, data=d1)
    p.sprzedaj_wszystko(cena=99.80, data=d2)

    assert p.akcje == 0
    assert p.gotowka == pytest.approx(9_922.94)


def test_progi_prowizji() -> None:
    assert oblicz_prowizje(1000.0, 0.0039, 5.0) == pytest.approx(5.0)
    assert oblicz_prowizje(2000.0, 0.0039, 5.0) == pytest.approx(7.80)


def test_historia_zawartosc() -> None:
    d = date(2026, 1, 2)
    p = Portfel(gotowka=5000.0)
    p.kup(n=10, cena=100.0, data=d)

    assert len(p.historia) == 1
    wpis = p.historia[0]
    assert wpis.data == d
    assert wpis.typ == TypTransakcji.KUPNO
    assert wpis.akcje == 10
    assert wpis.cena == pytest.approx(100.0)
    assert wpis.prowizja == pytest.approx(5.0)
    assert wpis.gotowka_po == pytest.approx(3_995.0)