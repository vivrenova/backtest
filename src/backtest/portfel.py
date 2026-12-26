from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
import math

from backtest.wyjatki import NiewystarczajaceSrodki, NiepoprawneParametryStrategii

_GROSZ = Decimal("0.01")


class TypTransakcji(StrEnum):
    """Typ operacji w historii portfela."""

    KUPNO = "KUPNO"
    SPRZEDAZ = "SPRZEDAZ"


@dataclass(frozen=True)
class Transakcja:
    """Pojedynczy wpis w historii portfela."""

    data: date
    typ: TypTransakcji
    akcje: int
    cena: float
    prowizja: float
    gotowka_po: float


def oblicz_prowizje(wartosc: float, prowizja_proc: float, prowizja_min: float) -> float:
    """Liczy prowizję max(proc * wartość, min) zaokrągloną do grosza (ROUND_HALF_UP).

    Używa Decimal(str(...)), aby uniknąć przeniesienia błędu binarnego float
    do arytmetyki dziesiętnej.
    """
    wartosc_d = Decimal(str(wartosc))
    proc_d = Decimal(str(prowizja_proc))
    min_d = Decimal(str(prowizja_min))

    prowizja_proc_kwota = (wartosc_d * proc_d).quantize(_GROSZ, rounding=ROUND_HALF_UP)
    prowizja_min_kwota = min_d.quantize(_GROSZ, rounding=ROUND_HALF_UP)
    return float(max(prowizja_proc_kwota, prowizja_min_kwota))


class Portfel:
    """Portfel akcyjny startujący wyłącznie z gotówką (brak ścieżki na startowe akcje)."""

    def __init__(
        self,
        gotowka: float,
        prowizja_proc: float = 0.0039,
        prowizja_min: float = 5.0,
    ) -> None:
        if not (math.isfinite(gotowka) and gotowka > 0.0):
            raise NiepoprawneParametryStrategii(
                f"Kapitał początkowy musi być skończoną liczbą dodatnią (otrzymano: {gotowka})."
            )
        if not (math.isfinite(prowizja_proc) and 0.0 <= prowizja_proc < 1.0):
            raise NiepoprawneParametryStrategii(
                f"Stawka prowizji musi mieścić się w [0, 1) (otrzymano: {prowizja_proc})."
            )
        if not (math.isfinite(prowizja_min) and prowizja_min >= 0.0):
            raise NiepoprawneParametryStrategii(
                f"Minimalna prowizja musi być skończoną liczbą nieujemną (otrzymano: {prowizja_min})."
            )

        self.gotowka: float = float(gotowka)
        self.akcje: int = 0
        self.prowizja_proc: float = float(prowizja_proc)
        self.prowizja_min: float = float(prowizja_min)
        self.historia: list[Transakcja] = []

    def _koszt_zakupu(self, n: int, cena: float) -> tuple[float, float]:
        wartosc = n * cena
        prowizja = oblicz_prowizje(wartosc, self.prowizja_proc, self.prowizja_min)
        return wartosc + prowizja, prowizja

    def kup(self, n: int, cena: float, data: date) -> float:
        """Kupuje jawnie n akcji po cenie `cena` w dniu `data`.

        Zwraca całkowity koszt transakcji (wartość + prowizja).
        Rzuca NiewystarczajaceSrodki, gdy gotówka nie pokrywa zakupu z prowizją.
        """
        koszt, prowizja = self._koszt_zakupu(n, cena)
        if koszt > self.gotowka:
            raise NiewystarczajaceSrodki(
                f"Brak środków na zakup {n} akcji po {cena} (koszt={koszt}, gotówka={self.gotowka})."
            )

        self.gotowka -= koszt
        self.akcje += n
        self.historia.append(
            Transakcja(
                data=data,
                typ=TypTransakcji.KUPNO,
                akcje=n,
                cena=float(cena),
                prowizja=prowizja,
                gotowka_po=self.gotowka,
            )
        )
        return koszt

    def kup_wszystko(self, cena: float, data: date) -> int:
        """Kupuje maksymalną liczbę akcji mieszczącą się w gotówce wraz z prowizją.

        Zwraca liczbę kupionych akcji (int). Gdy n == 0 (nie stać nawet na 1 akcję
        z prowizją), nie rzuca wyjątku, nie zmienia stanu i zwraca 0.
        """
        limit_proc = math.floor(self.gotowka / (cena * (1.0 + self.prowizja_proc)))
        limit_min = math.floor((self.gotowka - self.prowizja_min) / cena)
        n = max(0, min(limit_proc, limit_min))

        while n > 0 and self._koszt_zakupu(n, cena)[0] > self.gotowka:
            n -= 1

        while self._koszt_zakupu(n + 1, cena)[0] <= self.gotowka:
            n += 1

        if n == 0:
            return 0

        self.kup(n, cena, data)
        return n

    def sprzedaj(self, n: int, cena: float, data: date) -> float:
        """Sprzedaje jawnie n akcji po cenie `cena` w dniu `data`.

        Zwraca wpływy netto (wartość - prowizja).
        Rzuca NiewystarczajaceSrodki, gdy n przekracza posiadaną pozycję.
        """
        if n > self.akcje:
            raise NiewystarczajaceSrodki(
                f"Próba sprzedaży {n} akcji przy pozycji {self.akcje}."
            )

        wartosc = n * cena
        prowizja = oblicz_prowizje(wartosc, self.prowizja_proc, self.prowizja_min)
        wplywy_netto = wartosc - prowizja

        self.akcje -= n
        self.gotowka += wplywy_netto
        self.historia.append(
            Transakcja(
                data=data,
                typ=TypTransakcji.SPRZEDAZ,
                akcje=n,
                cena=float(cena),
                prowizja=prowizja,
                gotowka_po=self.gotowka,
            )
        )
        return wplywy_netto

    def sprzedaj_wszystko(self, cena: float, data: date) -> float:
        """Sprzedaje całą pozycję po cenie `cena` w dniu `data`.

        Zwraca wpływy netto (float). Rzuca NiewystarczajaceSrodki, gdy akcje == 0.
        """
        if self.akcje == 0:
            raise NiewystarczajaceSrodki("Brak akcji do sprzedaży.")
        return self.sprzedaj(self.akcje, cena, data)

    def wartosc(self, cena: float) -> float:
        """Zwraca niezaokrągloną wartość portfela (gotówka + akcje * cena) dla np.array_equal."""
        return self.gotowka + self.akcje * cena