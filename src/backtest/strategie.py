from __future__ import annotations

from abc import ABC, abstractmethod
import pandas as pd

from backtest.wskazniki import sma
from backtest.wyjatki import NiepoprawneParametryStrategii


class Strategia(ABC):
    """Bazowa klasa strategii zwracającej docelową pozycję na koniec bieżącego baru.

    Kontrakt sygnału: 1 oznacza pozycję długą (long), 0 oznacza gotówkę (brak pozycji),
    a -1 oznacza pozycję krótką (short). Strategia bez krótkiej sprzedaży nie zwraca -1.
    """

    @abstractmethod
    def sygnaly(self, dane: pd.DataFrame) -> pd.Series:
        """Zwraca Series intów (-1, 0, 1) o długości i indeksie zgodnym z dane."""


class PrzeciecieSMA(Strategia):
    """Strategia przecięcia krótkiej i długiej SMA bez krótkiej sprzedaży (zwraca 0 lub 1)."""

    def __init__(self, krotka: int, dluga: int) -> None:
        if krotka <= 0 or dluga <= 0:
            raise NiepoprawneParametryStrategii(
                f"Okresy SMA muszą być dodatnie (krótka={krotka}, długa={dluga})."
            )
        if krotka >= dluga:
            raise NiepoprawneParametryStrategii(
                f"Krótkie okno ({krotka}) musi być mniejsze niż długie ({dluga})."
            )
        self.krotka = krotka
        self.dluga = dluga

    def sygnaly(self, dane: pd.DataFrame) -> pd.Series:
        if "Close" not in dane.columns:
            raise NiepoprawneParametryStrategii(
                "Brak wymaganej kolumny 'Close' w danych wejściowych."
            )
        if self.dluga > len(dane):
            raise NiepoprawneParametryStrategii(
                f"Długie okno SMA ({self.dluga}) jest dłuższe niż liczba świec ({len(dane)})."
            )

        sma_krotka = sma(dane["Close"], self.krotka)
        sma_dluga = sma(dane["Close"], self.dluga)

        sygnaly = pd.Series(0, index=dane.index, dtype=int)
        aktywny = sma_krotka.notna() & sma_dluga.notna()
        sygnaly.loc[aktywny & (sma_krotka > sma_dluga)] = 1
        return sygnaly


class KupICzekaj(Strategia):
    """Strategia kup i trzymaj: zajmuje pozycję długą (1) od pierwszego baru."""

    def sygnaly(self, dane: pd.DataFrame) -> pd.Series:
        if len(dane) == 0:
            raise NiepoprawneParametryStrategii(
                "Nie można wygenerować sygnałów dla pustego zestawu danych."
            )
        return pd.Series(1, index=dane.index, dtype=int)