import pandas as pd
import pytest

from backtest.strategie import KupICzekaj, PrzeciecieSMA, Strategia
from backtest.wskazniki import sma
from backtest.wyjatki import NiepoprawneParametryStrategii


def _zbuduj_close(wartosci: list[float], index=None) -> pd.DataFrame:
    return pd.DataFrame({"Close": wartosci}, index=index)


# Kontrakt klasy podstawowej, wskaźnika i parametrów
def test_sma_z_niedodatnim_oknem_rzuca_niepoprawne_parametry():
    seria = pd.Series([10.0, 11.0, 12.0])
    with pytest.raises(NiepoprawneParametryStrategii):
        sma(seria, okno=0)


def test_abstrakcyjna_strategia_nie_pozwala_na_bezposrednia_instancje():
    with pytest.raises(TypeError):
        Strategia()


def test_klasy_dziedzicza_po_strategia():
    assert issubclass(PrzeciecieSMA, Strategia)
    assert issubclass(KupICzekaj, Strategia)


@pytest.mark.parametrize("krotka,dluga", [(0, 5), (5, 0), (-3, 5), (5, -2)])
def test_niedodatnie_okresy_w_konstruktorze_rzucaja_niepoprawne_parametry(krotka, dluga):
    with pytest.raises(NiepoprawneParametryStrategii):
        PrzeciecieSMA(krotka=krotka, dluga=dluga)


@pytest.mark.parametrize("krotka,dluga", [(5, 5), (8, 5)])
def test_krotkie_okno_wieksze_lub_rowne_dlugiemu_rzuca_niepoprawne_parametry(krotka, dluga):
    with pytest.raises(NiepoprawneParametryStrategii):
        PrzeciecieSMA(krotka=krotka, dluga=dluga)

# Walidacja danych wejściowych w sygnaly
def test_brak_kolumny_close_rzuca_niepoprawne_parametry():
    strategia = PrzeciecieSMA(krotka=2, dluga=3)
    df = pd.DataFrame({"Open": [10.0, 11.0, 12.0]})
    with pytest.raises(NiepoprawneParametryStrategii):
        strategia.sygnaly(df)


def test_okno_dluzsze_niz_szereg_rzuca_niepoprawne_parametry():
    strategia = PrzeciecieSMA(krotka=2, dluga=5)
    df = _zbuduj_close([10.0, 11.0, 12.0])
    with pytest.raises(NiepoprawneParametryStrategii):
        strategia.sygnaly(df)


def test_kup_i_czekaj_na_pustych_danych_rzuca_niepoprawne_parametry():
    strategia = KupICzekaj()
    df = _zbuduj_close([])
    with pytest.raises(NiepoprawneParametryStrategii):
        strategia.sygnaly(df)


# Forma wyjściowa, warm-up i logika sygnałów
def test_dlugosc_i_indeks_sygnalow_zgodne_z_danymi():
    indeks = pd.Index(["d0", "d1", "d2", "d3", "d4"])
    df = _zbuduj_close([10.0, 11.0, 12.0, 13.0, 14.0], index=indeks)

    for strategia in (PrzeciecieSMA(krotka=2, dluga=3), KupICzekaj()):
        wynik = strategia.sygnaly(df)
        assert len(wynik) == len(df)
        assert wynik.index.equals(df.index)
        assert wynik.dtype == int


def test_warm_up_pierwsze_dluga_minus_jeden_sygnalow_to_zero():
    strategia = PrzeciecieSMA(krotka=2, dluga=4)
    df = _zbuduj_close([100.0, 90.0, 80.0, 70.0, 200.0, 210.0])
    wynik = strategia.sygnaly(df)
    assert wynik.iloc[:3].tolist() == [0, 0, 0]


def test_przeciecie_w_gore_daje_jeden_dokladnie_na_barze_przeciecia():
    strategia = PrzeciecieSMA(krotka=2, dluga=3)
    df = _zbuduj_close([10.0, 10.0, 10.0, 20.0, 20.0])
    wynik = strategia.sygnaly(df)
    assert wynik.tolist() == [0, 0, 0, 1, 1]


def test_przeciecie_w_dol_daje_zero_dokladnie_na_barze_przeciecia():
    strategia = PrzeciecieSMA(krotka=2, dluga=3)
    df = _zbuduj_close([10.0, 10.0, 10.0, 20.0, 20.0, 1.0])
    wynik = strategia.sygnaly(df)
    assert wynik.tolist() == [0, 0, 0, 1, 1, 0]


def test_kup_i_czekaj_zwraca_same_jedynki():
    strategia = KupICzekaj()
    df = _zbuduj_close([50.0, 40.0, 60.0, 30.0])
    wynik = strategia.sygnaly(df)
    assert wynik.tolist() == [1, 1, 1, 1]


# Testy na brak funkcji look-ahead
def test_brak_look_ahead_przeciecie_sma():
    strategia = PrzeciecieSMA(krotka=2, dluga=3)
    pelne = _zbuduj_close([10.0, 12.0, 9.0, 15.0, 14.0, 19.0, 11.0, 16.0])
    pelne_sygnaly = strategia.sygnaly(pelne)

    for t in range(2, len(pelne)):
        obciete = pelne.iloc[: t + 1]
        sygnaly_do_t = strategia.sygnaly(obciete)
        assert sygnaly_do_t.iloc[t] == pelne_sygnaly.iloc[t]


def test_brak_look_ahead_kup_i_czekaj():
    strategia = KupICzekaj()
    pelne = _zbuduj_close([10.0, 12.0, 9.0, 15.0, 14.0])
    pelne_sygnaly = strategia.sygnaly(pelne)

    for t in range(len(pelne)):
        obciete = pelne.iloc[: t + 1]
        sygnaly_do_t = strategia.sygnaly(obciete)
        assert sygnaly_do_t.iloc[t] == pelne_sygnaly.iloc[t]