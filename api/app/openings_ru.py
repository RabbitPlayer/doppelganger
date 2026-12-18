"""Russian names of opening families. Unknown ones keep their English name."""

from __future__ import annotations

import re

_NAMES = {
    "Alekhine Defense": "Защита Алехина",
    "Amar Opening": "Дебют Амара",
    "Anderssen Opening": "Дебют Андерсена",
    "Benko Gambit": "Волжский гамбит",
    "Benoni Defense": "Защита Бенони",
    "Bird Opening": "Дебют Бёрда",
    "Bishop's Opening": "Дебют слона",
    "Blackmar-Diemer Gambit": "Гамбит Блэкмара-Димера",
    "Bogo-Indian Defense": "Защита Боголюбова",
    "Budapest Gambit": "Будапештский гамбит",
    "Budapest Defense": "Будапештский гамбит",
    "Caro-Kann Defense": "Защита Каро-Канн",
    "Catalan Opening": "Каталонское начало",
    "Center Game": "Центральный дебют",
    "Clemenz Opening": "Дебют Клеменца",
    "Colle System": "Система Колле",
    "Czech Defense": "Чешская защита",
    "Danish Gambit": "Северный гамбит",
    "Dutch Defense": "Голландская защита",
    "East Indian Defense": "Восточноиндийская защита",
    "Elephant Gambit": "Слоновый гамбит",
    "English Defense": "Английская защита",
    "English Opening": "Английское начало",
    "Englund Gambit": "Гамбит Энглунда",
    "Four Knights Game": "Дебют четырёх коней",
    "French Defense": "Французская защита",
    "Giuoco Piano Game": "Итальянская партия",
    "Grob Opening": "Дебют Гроба",
    "Grünfeld Defense": "Защита Грюнфельда",
    "Horwitz Defense": "Защита Горвица",
    "Hungarian Opening": "Венгерский дебют",
    "Indian Defense": "Индийская защита",
    "Italian Game": "Итальянская партия",
    "King's Fianchetto Opening": "Королевское фианкетто",
    "King's Gambit": "Королевский гамбит",
    "King's Indian Attack": "Староиндийское начало",
    "King's Indian Defense": "Староиндийская защита",
    "King's Knight Opening": "Дебют королевского коня",
    "King's Pawn Game": "Дебют королевской пешки",
    "King's Pawn Opening": "Дебют королевской пешки",
    "Latvian Gambit": "Латышский гамбит",
    "Lion Defense": "Защита Льва",
    "London System": "Лондонская система",
    "Mieses Opening": "Дебют Мизеса",
    "Modern Defense": "Современная защита",
    "Neo Grünfeld Defense": "Защита Неогрюнфельд",
    "Nimzo-Indian Defense": "Защита Нимцовича",
    "Nimzo-Larsen Attack": "Дебют Ларсена",
    "Nimzowitsch Larsen Attack": "Дебют Ларсена",
    "Nimzowitsch Defense": "Дебют Нимцовича",
    "Old Benoni Defense": "Старый Бенони",
    "Old Indian Defense": "Староиндийская защита (старая система)",
    "Owen Defense": "Защита Оуэна",
    "Petrov's Defense": "Русская партия",
    "Philidor Defense": "Защита Филидора",
    "Pirc Defense": "Защита Пирца",
    "Polish Defense": "Польская защита",
    "Polish Opening": "Дебют Сокольского",
    "Ponziani Opening": "Дебют Понциани",
    "Queen's Gambit": "Ферзевый гамбит",
    "Queen's Indian Defense": "Новоиндийская защита",
    "Queen's Pawn Game": "Дебют ферзевых пешек",
    "Queen's Pawn Opening": "Дебют ферзевых пешек",
    "Rapport-Jobava System": "Система Раппорта-Джобавы",
    "Rat Defense": "Защита «Крыса»",
    "Réti Opening": "Дебют Рети",
    "Reti Opening": "Дебют Рети",
    "Richter Veresov Attack": "Дебют Вересова",
    "Ruy Lopez": "Испанская партия",
    "Saragossa Opening": "Сарагосский дебют",
    "Scandinavian Defense": "Скандинавская защита",
    "Scotch Game": "Шотландская партия",
    "Semi-Slav Defense": "Полуславянская защита",
    "Sicilian Defense": "Сицилианская защита",
    "Slav Defense": "Славянская защита",
    "St. George Defense": "Защита Святого Георгия",
    "Tarrasch Defense": "Защита Тарраша",
    "Three Knights Opening": "Дебют трёх коней",
    "Torre Attack": "Атака Торре",
    "Trompowsky Attack": "Атака Тромповского",
    "Unknown": "Неизвестный дебют",
    "Van Geet Opening": "Дебют Ван Гета",
    "Van't Kruijs Opening": "Дебют Вант-Круйса",
    "Vienna Game": "Венская партия",
    "Vienna Gambit": "Венский гамбит",
    "Zukertort Opening": "Дебют Цукерторта",
}


def _key(name: str) -> str:
    """'Petrov's Defense', 'Petrovs Defense' and 'Semi-Slav Defense', 'Semi Slav Defense' are the same opening."""
    name = name.split("...")[0].split(", with")[0].replace("'", "").replace("’", "")
    words = re.sub(r"[^\w]+", " ", name).lower().split()
    return "".join(words)


_BY_KEY = {_key(english): russian for english, russian in _NAMES.items()}
# The possessive is written both ways: "Alekhine Defense" and "Alekhines Defense".
_BY_KEY |= {_key(english.replace(" ", "s ", 1)): russian for english, russian in _NAMES.items()
            if _key(english.replace(" ", "s ", 1)) not in _BY_KEY}


def russian_opening(name: str) -> str:
    return _BY_KEY.get(_key(name), name)
