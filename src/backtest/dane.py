from __future__ import annotations

from datetime import date
from pathlib import Path
import pandas as pd

from backtest.wyjatki import BladDanych, NiepoprawneParametryStrategii

WYMAGANE_KOLUMNY = ("Date", "Open", "High", "Low", "Close", "Volume")
KOLUMNY_CEN = ("Open", "High", "Low", "Close")


def _wczytaj_surowy_csv(sciezka: str | Path) -> pd.DataFrame:
    """Wczytuje plik CSV z dysku po sprawdzeniu jego istnienia i niepustego rozmiaru."""
    plik = Path(sciezka)
    if not plik.is_file():
        raise BladDanych(f"Nie znaleziono pliku z danymi: {plik}")
    if plik.stat().st_size == 0:
        raise BladDanych(f"Plik z danymi jest pusty: {plik}")

    try:
        return pd.read_csv(plik)
    except Exception as exc:
        raise BladDanych(f"Nie udało się odczytać pliku CSV '{plik}': {exc}") from exc


def _sprawdz_strukture_tabeli(df: pd.DataFrame) -> None:
    """Weryfikuje obecność wymaganych kolumn i co najmniej jednego wiersza danych."""
    brakujace = [col for col in WYMAGANE_KOLUMNY if col not in df.columns]
    if brakujace:
        raise BladDanych(f"Brak wymaganych kolumn: {', '.join(brakujace)}")
    if df.empty:
        raise BladDanych("Tabela danych zawiera nagłówek, ale nie ma żadnych wierszy.")


def _zwaliduj_i_skonwertuj_typy(df: pd.DataFrame) -> pd.DataFrame:
    """Konwertuje typy kolumn i odrzuca puste, nieparsowalne lub niedodatnie/ujemne wartości."""
    wynik = df.copy()

    try:
        daty_parsowane = pd.to_datetime(wynik["Date"], format="%Y-%m-%d", errors="raise")
    except (ValueError, TypeError) as exc:
        raise BladDanych(f"Niepoprawny format daty w kolumnie 'Date': {exc}") from exc
    wynik["Date"] = daty_parsowane.dt.date

    for col in KOLUMNY_CEN:
        try:
            wartosci = pd.to_numeric(wynik[col], errors="raise")
        except (ValueError, TypeError) as exc:
            raise BladDanych(f"Niepoprawna wartość liczbowa w kolumnie '{col}': {exc}") from exc
        if wartosci.isna().any() or (wartosci <= 0).any():
            raise BladDanych(
                f"Kolumna '{col}' zawiera puste, niepoprawne lub niedodatnie wartości."
            )
        wynik[col] = wartosci.astype(float)

    try:
        wolumen = pd.to_numeric(wynik["Volume"], errors="raise")
    except (ValueError, TypeError) as exc:
        raise BladDanych(f"Niepoprawna wartość w kolumnie 'Volume': {exc}") from exc
    if wolumen.isna().any() or (wolumen < 0).any():
        raise BladDanych(
            "Kolumna 'Volume' zawiera puste, niepoprawne lub ujemne wartości."
        )
    wynik["Volume"] = wolumen.astype(float)

    return wynik


def _sprawdz_inwarianty_swiecy(df: pd.DataFrame) -> None:
    """Sprawdza relacje logiczne między Open, High, Low i Close dla każdej świecy."""
    bledna_swieca = (
        (df["Low"] > df["High"])
        | (df["Open"] < df["Low"])
        | (df["Open"] > df["High"])
        | (df["Close"] < df["Low"])
        | (df["Close"] > df["High"])
    )
    if bledna_swieca.any():
        wiersze = df.index[bledna_swieca].tolist()
        raise BladDanych(
            f"Naruszenie inwariantów świecy (Open/High/Low/Close) w wierszach: {wiersze}"
        )


def _sprawdz_duplikaty_dat(df: pd.DataFrame) -> None:
    """Rzuca BladDanych, jeśli w szeregu czasowym występują zduplikowane daty."""
    if df["Date"].duplicated().any():
        duplikaty = sorted(set(df.loc[df["Date"].duplicated(), "Date"].tolist()))
        raise BladDanych(f"Wykryto zduplikowane daty w szeregu czasowym: {duplikaty}")


def _przytnij_do_zakresu(
    df: pd.DataFrame,
    data_od: date | None,
    data_do: date | None,
    min_swiec: int,
) -> pd.DataFrame:
    """Filtruje dane do żądanego przedziału dat i sprawdza minimalną liczbę świec."""
    if min_swiec < 1:
        raise NiepoprawneParametryStrategii(
            f"Minimalna liczba świec musi wynosić co najmniej 1 (otrzymano: {min_swiec})."
        )
    if data_od is not None and data_do is not None and data_od > data_do:
        raise NiepoprawneParametryStrategii(
            f"Data początkowa ({data_od}) jest późniejsza niż końcowa ({data_do})."
        )

    maska = pd.Series(True, index=df.index)
    if data_od is not None:
        maska &= df["Date"] >= data_od
    if data_do is not None:
        maska &= df["Date"] <= data_do

    df_zakres = df.loc[maska].reset_index(drop=True)
    if len(df_zakres) < min_swiec:
        raise BladDanych(
            f"Za mało świec w żądanym zakresie ({len(df_zakres)} < {min_swiec})."
        )
    return df_zakres


def wczytaj_dane_csv(
    sciezka: str | Path,
    *,
    data_od: date | None = None,
    data_do: date | None = None,
    min_swiec: int = 1,
) -> pd.DataFrame:
    """Wczytuje i waliduje dane OHLCV z pliku CSV zgodnie z kontraktem danych."""
    df = _wczytaj_surowy_csv(sciezka)
    _sprawdz_strukture_tabeli(df)
    df = _zwaliduj_i_skonwertuj_typy(df)
    _sprawdz_inwarianty_swiecy(df)
    _sprawdz_duplikaty_dat(df)
    df = df.sort_values("Date", ascending=True).reset_index(drop=True)
    return _przytnij_do_zakresu(df, data_od=data_od, data_do=data_do, min_swiec=min_swiec)