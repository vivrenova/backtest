from datetime import date
import pandas as pd
import pytest

from backtest.dane import (
    _przytnij_do_zakresu,
    _sprawdz_duplikaty_dat,
    _sprawdz_inwarianty_swiecy,
    _sprawdz_strukture_tabeli,
    _wczytaj_surowy_csv,
    _zwaliduj_i_skonwertuj_typy,
    wczytaj_dane_csv,
)

from backtest.wyjatki import (
    BladBacktestu,
    BladDanych,
    NiepoprawneParametryStrategii,
    NiewystarczajaceSrodki,
)


def _zbuduj_df(wiersze: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(wiersze)


def _poprawne_wiersze() -> list[dict]:
    return [
        {
            "Date": "2024-01-02",
            "Open": 100.0,
            "High": 105.0,
            "Low": 99.0,
            "Close": 104.0,
            "Volume": 1000.0,
        },
        {
            "Date": "2024-01-03",
            "Open": 104.0,
            "High": 106.0,
            "Low": 102.0,
            "Close": 103.0,
            "Volume": 1500.0,
        },
        {
            "Date": "2024-01-04",
            "Open": 103.0,
            "High": 108.0,
            "Low": 101.0,
            "Close": 107.0,
            "Volume": 0.0,
        },
    ]


# Odczytywanie pliku CSV z dysku
def test_brak_pliku_rzuca_blad_danych(tmp_path):
    nieistniejacy = tmp_path / "brak.csv"
    with pytest.raises(BladDanych, match="Nie znaleziono pliku"):
        _wczytaj_surowy_csv(nieistniejacy)


def test_pusty_plik_0_bajtow_rzuca_blad_danych(tmp_path):
    pusty = tmp_path / "pusty.csv"
    pusty.write_bytes(b"")
    with pytest.raises(BladDanych, match="jest pusty"):
        _wczytaj_surowy_csv(pusty)


def test_uszkodzony_csv_nieparsowalny_rzuca_blad_danych(tmp_path):
    zepsuty = tmp_path / "zepsuty.csv"
    zepsuty.write_text('Date,Open\n"niezamkniety_cudzyslow,100\n', encoding="utf-8")
    with pytest.raises(BladDanych, match="Nie udało się odczytać pliku CSV"):
        _wczytaj_surowy_csv(zepsuty)


def test_wczytanie_poprawnego_pliku_z_dysku(tmp_path):
    plik = tmp_path / "ok.csv"
    plik.write_text(
        "Date,Open,High,Low,Close,Volume\n2024-01-02,10,12,9,11,500\n",
        encoding="utf-8",
    )
    df = _wczytaj_surowy_csv(plik)
    assert len(df) == 1
    assert list(df.columns) == ["Date", "Open", "High", "Low", "Close", "Volume"]


# Struktura tabeli
def test_brak_kolumny_volume_rzuca_blad_danych():
    df = _zbuduj_df([{"Date": "2024-01-02", "Open": 10, "High": 12, "Low": 9, "Close": 11}])
    with pytest.raises(BladDanych, match="Volume"):
        _sprawdz_strukture_tabeli(df)


def test_polskie_nazwy_kolumn_rzucaja_blad_danych():
    df = _zbuduj_df(
        [{"Data": "2024-01-02", "Otwarcie": 10, "Najwyzszy": 12, "Najnizszy": 9, "Zamkniecie": 11, "Wolumen": 100}]
    )
    with pytest.raises(BladDanych, match="Brak wymaganych kolumn"):
        _sprawdz_strukture_tabeli(df)


def test_sam_naglowek_bez_wierszy_rzuca_blad_danych():
    df = pd.DataFrame(columns=["Date", "Open", "High", "Low", "Close", "Volume"])
    with pytest.raises(BladDanych, match="nie ma żadnych wierszy"):
        _sprawdz_strukture_tabeli(df)


# Walidacja typów i wartości
def test_zly_format_daty_rzuca_blad_danych():
    wiersze = _poprawne_wiersze()
    wiersze[0]["Date"] = "02-01-2024"
    with pytest.raises(BladDanych, match="Date"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


def test_tekst_w_cenie_close_rzuca_blad_danych():
    wiersze = _poprawne_wiersze()
    wiersze[1]["Close"] = "brak_danych"
    with pytest.raises(BladDanych, match="Close"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


def test_tekst_w_wolumenie_rzuca_blad_danych():
    wiersze = _poprawne_wiersze()
    wiersze[1]["Volume"] = "nie_liczba"
    with pytest.raises(BladDanych, match="Volume"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


def test_nan_w_cenie_open_rzuca_blad_danych():
    wiersze = _poprawne_wiersze()
    wiersze[0]["Open"] = None
    with pytest.raises(BladDanych, match="Open"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


@pytest.mark.parametrize("niepoprawna_cena", [0.0, -5.5])
def test_niedodatnia_cena_rzuca_blad_danych(niepoprawna_cena):
    wiersze = _poprawne_wiersze()
    wiersze[0]["Low"] = niepoprawna_cena
    with pytest.raises(BladDanych, match="Low"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


def test_ujemny_wolumen_rzuca_blad_danych():
    wiersze = _poprawne_wiersze()
    wiersze[0]["Volume"] = -1
    with pytest.raises(BladDanych, match="Volume"):
        _zwaliduj_i_skonwertuj_typy(_zbuduj_df(wiersze))


def test_zerowy_wolumen_jest_dozwolony_i_konwertowany_na_float():
    df = _zwaliduj_i_skonwertuj_typy(_zbuduj_df(_poprawne_wiersze()))
    assert df["Volume"].dtype == float
    assert df.loc[2, "Volume"] == 0.0


# Inwarianci świecy
def test_low_wieksze_od_high_rzuca_blad_danych():
    df = _zbuduj_df([{"Open": 100.0, "High": 98.0, "Low": 99.0, "Close": 98.5}])
    with pytest.raises(BladDanych, match=r"wierszach: \[0\]"):
        _sprawdz_inwarianty_swiecy(df)


def test_open_ponizej_low_rzuca_blad_danych():
    df = _zbuduj_df([{"Open": 95.0, "High": 105.0, "Low": 99.0, "Close": 102.0}])
    with pytest.raises(BladDanych, match="inwariantów świecy"):
        _sprawdz_inwarianty_swiecy(df)


def test_open_powyzej_high_rzuca_blad_danych():
    df = _zbuduj_df([{"Open": 106.0, "High": 105.0, "Low": 99.0, "Close": 102.0}])
    with pytest.raises(BladDanych, match="inwariantów świecy"):
        _sprawdz_inwarianty_swiecy(df)


def test_close_ponizej_low_rzuca_blad_danych():
    df = _zbuduj_df([{"Open": 100.0, "High": 105.0, "Low": 99.0, "Close": 98.0}])
    with pytest.raises(BladDanych, match="inwariantów świecy"):
        _sprawdz_inwarianty_swiecy(df)


def test_close_powyzej_high_rzuca_blad_danych():
    df = _zbuduj_df([{"Open": 100.0, "High": 105.0, "Low": 99.0, "Close": 106.0}])
    with pytest.raises(BladDanych, match="inwariantów świecy"):
        _sprawdz_inwarianty_swiecy(df)


def test_swieca_brzegowa_open_rowne_low_close_rowne_high_przechodzi():
    df = _zbuduj_df([{"Open": 99.0, "High": 105.0, "Low": 99.0, "Close": 105.0}])
    _sprawdz_inwarianty_swiecy(df)


# Daty, sortowanie i luki w szeregach czasowych
def test_duplikat_daty_rzuca_blad_danych():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}, {"Date": date(2024, 1, 2)}])
    with pytest.raises(BladDanych, match="zduplikowane daty"):
        _sprawdz_duplikaty_dat(df)


def test_odwrotna_kolejnosc_wierszy_jest_sortowana_rosnaco(tmp_path):
    plik = tmp_path / "odwrotny.csv"
    plik.write_text(
        "Date,Open,High,Low,Close,Volume\n"
        "2024-01-05,103,108,101,107,300\n"
        "2024-01-02,100,105,99,104,100\n",
        encoding="utf-8",
    )
    wynik = wczytaj_dane_csv(plik)
    assert wynik["Date"].tolist() == [date(2024, 1, 2), date(2024, 1, 5)]


def test_luka_w_szeregu_czasowym_nie_jest_uzupelniana_sztucznymi_swiecami(tmp_path):
    plik = tmp_path / "luka.csv"
    plik.write_text(
        "Date,Open,High,Low,Close,Volume\n"
        "2024-01-02,100,105,99,104,100\n"
        "2024-01-10,105,109,104,108,200\n",
        encoding="utf-8",
    )
    wynik = wczytaj_dane_csv(plik)
    assert len(wynik) == 2
    assert wynik["Date"].tolist() == [date(2024, 1, 2), date(2024, 1, 10)]


# Ograniczenie zakresu i sprawdzenie liczby świec
def test_data_od_pozniejsza_niz_data_do_rzuca_niepoprawne_parametry():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}])
    with pytest.raises(NiepoprawneParametryStrategii, match="późniejsza niż końcowa"):
        _przytnij_do_zakresu(
            df,
            data_od=date(2024, 1, 10),
            data_do=date(2024, 1, 2),
            min_swiec=1,
        )


def test_min_swiec_ponizej_jedynki_rzuca_niepoprawne_parametry():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}])
    with pytest.raises(NiepoprawneParametryStrategii, match="co najmniej 1"):
        _przytnij_do_zakresu(df, data_od=None, data_do=None, min_swiec=0)


def test_zakres_poza_danymi_rzuca_blad_danych():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}, {"Date": date(2024, 1, 3)}])
    with pytest.raises(BladDanych, match="Za mało świec"):
        _przytnij_do_zakresu(
            df,
            data_od=date(2025, 1, 1),
            data_do=date(2025, 1, 10),
            min_swiec=1,
        )


def test_za_malo_swiec_w_zakresie_rzuca_blad_danych():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}, {"Date": date(2024, 1, 3)}])
    with pytest.raises(BladDanych, match="2 < 5"):
        _przytnij_do_zakresu(df, data_od=None, data_do=None, min_swiec=5)


def test_dokladnie_min_swiec_w_zakresie_przechodzi():
    df = _zbuduj_df([{"Date": date(2024, 1, 2)}, {"Date": date(2024, 1, 3)}])
    wynik = _przytnij_do_zakresu(df, data_od=None, data_do=None, min_swiec=2)
    assert len(wynik) == 2


def test_graniczne_daty_data_od_i_data_do_wlacznie_w_zakresie():
    df = _zbuduj_df(
        [
            {"Date": date(2024, 1, 2), "Close": 100.0},
            {"Date": date(2024, 1, 3), "Close": 101.0},
            {"Date": date(2024, 1, 4), "Close": 102.0},
        ]
    )
    wynik = _przytnij_do_zakresu(
        df,
        data_od=date(2024, 1, 2),
        data_do=date(2024, 1, 4),
        min_swiec=3,
    )
    assert wynik["Date"].tolist() == [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)]


def test_tylko_data_od_bez_data_do():
    df = _zbuduj_df(
        [
            {"Date": date(2024, 1, 2), "Close": 100.0},
            {"Date": date(2024, 1, 3), "Close": 101.0},
            {"Date": date(2024, 1, 4), "Close": 102.0},
        ]
    )
    wynik = _przytnij_do_zakresu(df, data_od=date(2024, 1, 3), data_do=None, min_swiec=1)
    assert wynik["Date"].tolist() == [date(2024, 1, 3), date(2024, 1, 4)]


def test_tylko_data_do_bez_data_od():
    df = _zbuduj_df(
        [
            {"Date": date(2024, 1, 2), "Close": 100.0},
            {"Date": date(2024, 1, 3), "Close": 101.0},
            {"Date": date(2024, 1, 4), "Close": 102.0},
        ]
    )
    wynik = _przytnij_do_zakresu(df, data_od=None, data_do=date(2024, 1, 3), min_swiec=1)
    assert wynik["Date"].tolist() == [date(2024, 1, 2), date(2024, 1, 3)]


def test_poprawne_przyciecie_zakresu_zwraca_podzbior():
    df = _zbuduj_df(
        [
            {"Date": date(2024, 1, 2), "Close": 100.0},
            {"Date": date(2024, 1, 3), "Close": 101.0},
            {"Date": date(2024, 1, 4), "Close": 102.0},
        ]
    )
    wynik = _przytnij_do_zakresu(
        df,
        data_od=date(2024, 1, 3),
        data_do=date(2024, 1, 4),
        min_swiec=2,
    )
    assert wynik["Date"].tolist() == [date(2024, 1, 3), date(2024, 1, 4)]

# Hierarchia wyjątków
def test_wszystkie_wyjatki_dziedzicza_po_blad_backtestu():
    assert issubclass(BladDanych, BladBacktestu)
    assert issubclass(NiepoprawneParametryStrategii, BladBacktestu)
    assert issubclass(NiewystarczajaceSrodki, BladBacktestu)