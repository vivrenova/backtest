class BladBacktestu(Exception):
    """Bazowy wyjątek dla wszystkich błędów domeny backtestu."""


class BladDanych(BladBacktestu):
    """Rzucany, gdy dane wejściowe są uszkodzone, niekompletne lub niezgodne z żądanym zakresem."""


class NiewystarczajaceSrodki(BladBacktestu):
    """Rzucany, gdy dostępny kapitał lub wielkość pozycji nie wystarcza do wykonania operacji."""


class NiepoprawneParametryStrategii(BladBacktestu):
    """Rzucany, gdy parametry przekazane do strategii lub backtestu są nieprawidłowe lub sprzeczne."""