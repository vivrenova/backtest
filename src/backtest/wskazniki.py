from __future__ import annotations

import pandas as pd

from backtest.wyjatki import NiepoprawneParametryStrategii


def sma(seria: pd.Series, okno: int) -> pd.Series:
    """Oblicza prostą średnią kroczącą (SMA) dla zadanego okna."""
    if okno <= 0:
        raise NiepoprawneParametryStrategii(
            f"Okno SMA musi być większe od 0 (otrzymano: {okno})."
        )
    return seria.rolling(window=okno, min_periods=okno).mean()