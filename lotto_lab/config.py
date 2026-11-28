from dataclasses import dataclass

@dataclass(frozen=True)
class GameConfig:
    key: str
    name: str
    choose: int
    maximum: int
    mirror_url: str
    bonus_count: int = 0

GAMES = {
    "power_655": GameConfig(
        "power_655", "Power 6/55", 6, 55,
        "https://raw.githubusercontent.com/vietvudanh/vietlott-data/master/data/power655.jsonl",
        bonus_count=1,
    ),
    "power_645": GameConfig(
        "power_645", "Mega 6/45", 6, 45,
        "https://raw.githubusercontent.com/vietvudanh/vietlott-data/master/data/power645.jsonl",
        bonus_count=0,
    ),
    "power_535": GameConfig(
        "power_535", "Lotto 5/35", 5, 35,
        "https://raw.githubusercontent.com/vietvudanh/vietlott-data/master/data/power535.jsonl",
        bonus_count=1,
    ),
}

APP_NAME = "LottoLab"
from .version import APP_VERSION
MIRROR_NAME = "vietvudanh/vietlott-data (community mirror)"
