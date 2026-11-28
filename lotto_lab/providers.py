from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple
import json
import urllib.request
import re
import csv
from datetime import datetime, timezone
from pathlib import Path
from .config import GAMES

class DataError(ValueError):
    pass

class Provider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass
        
    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass
        
    @property
    @abstractmethod
    def source_family(self) -> str:
        pass

    @property
    @abstractmethod
    def independence_group(self) -> str:
        pass

    @property
    @abstractmethod
    def is_official(self) -> bool:
        pass

    @abstractmethod
    def fetch(self, game_key: str) -> List[Dict[str, Any]]:
        pass

def validate_draw(game_key, draw_id, draw_date, result) -> Tuple[List[int], List[int]]:
    cfg = GAMES[game_key]
    if not draw_id:
        raise DataError("Missing draw id")
    try:
        datetime.strptime(str(draw_date)[:10], "%Y-%m-%d")
    except Exception as e:
        raise DataError(f"Invalid date {draw_date!r}") from e
    vals = [int(x) for x in result]
    need = cfg.choose + cfg.bonus_count
    if len(vals) < cfg.choose:
        raise DataError(f"Expected at least {cfg.choose} numbers, got {len(vals)}")
    main = vals[:cfg.choose]
    bonus = vals[cfg.choose:need]
    if len(set(main)) != len(main):
        raise DataError(f"Duplicate main numbers in draw {draw_id}")
    if any(n < 1 or n > cfg.maximum for n in main):
        raise DataError(f"Main number outside 1..{cfg.maximum} in draw {draw_id}")
    if any(n < 1 or n > cfg.maximum for n in bonus):
        raise DataError(f"Bonus number outside 1..{cfg.maximum} in draw {draw_id}")
    return sorted(main), bonus

class CommunityMirrorProvider(Provider):
    @property
    def provider_id(self): return "community_mirror"
    @property
    def provider_name(self): return "Community Mirror (vietvudanh/vietlott-data)"
    @property
    def source_family(self): return "vietlott-derived"
    @property
    def independence_group(self): return "group_vietvudanh"
    @property
    def is_official(self): return False

    def fetch(self, game_key: str) -> List[Dict[str, Any]]:
        cfg = GAMES[game_key]
        req = urllib.request.Request(cfg.mirror_url, headers={"User-Agent": "LottoLab/0.2"})
        with urllib.request.urlopen(req, timeout=25) as r:
            text = r.read().decode("utf-8")
        
        observations = []
        for lineno, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line: continue
            try:
                obj = json.loads(line)
                main, bonus = validate_draw(game_key, obj.get("id"), obj.get("date"), obj.get("result") or [])
                observations.append({
                    "game": game_key,
                    "draw_id": str(obj["id"]),
                    "draw_date": str(obj["date"])[:10],
                    "numbers": main,
                    "bonus": bonus,
                    "jackpot": float(obj.get("jackpot", 0)),
                    "provider_id": self.provider_id,
                    "source_family": self.source_family,
                    "independence_group": self.independence_group,
                    "source_url": cfg.mirror_url,
                    "raw_payload": obj
                })
            except Exception:
                pass
        return observations

class OfficialProvider(Provider):
    @property
    def provider_id(self): return "official"
    @property
    def provider_name(self): return "Official Vietlott (Placeholder)"
    @property
    def source_family(self): return "vietlott-official"
    @property
    def independence_group(self): return "group_vietlott_official"
    @property
    def is_official(self): return True

    def fetch(self, game_key: str) -> List[Dict[str, Any]]:
        raise NotImplementedError("Official source direct fetch not implemented yet. Please use Local CSV/JSONL import.")

def parse_numbers(s):
    return [int(x) for x in re.findall(r"\d+", s or "")]

class LocalFileProvider(Provider):
    def __init__(self, file_path: Path, source_family: str = "unknown", independence_group: str = "unknown"):
        self.file_path = Path(file_path)
        self._source_family = source_family
        self._independence_group = independence_group
    
    @property
    def provider_id(self): return f"local_{self.file_path.name}"
    @property
    def provider_name(self): return f"Local File ({self.file_path.name})"
    @property
    def source_family(self): return self._source_family
    @property
    def independence_group(self): return self._independence_group
    @property
    def is_official(self): return False

    def fetch(self, game_key: str) -> List[Dict[str, Any]]:
        path = self.file_path
        observations = []
        if path.suffix.lower() in {".jsonl", ".ndjson"}:
            text = path.read_text(encoding="utf-8-sig")
            for lineno, line in enumerate(text.splitlines(), 1):
                line = line.strip()
                if not line: continue
                try:
                    obj = json.loads(line)
                    main, bonus = validate_draw(game_key, obj.get("id"), obj.get("date"), obj.get("result") or [])
                    observations.append({
                        "game": game_key,
                        "draw_id": str(obj["id"]),
                        "draw_date": str(obj["date"])[:10],
                        "numbers": main,
                        "bonus": bonus,
                        "jackpot": float(obj.get("jackpot", 0)),
                        "provider_id": self.provider_id,
                        "source_family": self.source_family,
                        "independence_group": self.independence_group,
                        "source_url": f"file://{path.name}",
                        "raw_payload": obj
                    })
                except Exception: pass
        elif path.suffix.lower() == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    try:
                        draw_id = row.get("id") or row.get("draw_id") or row.get("ky") or row.get("draw")
                        date = row.get("date") or row.get("draw_date") or row.get("ngay")
                        nums = row.get("numbers") or row.get("result") or row.get("ketqua")
                        main, bonus = validate_draw(game_key, draw_id, date, parse_numbers(nums))
                        observations.append({
                            "game": game_key,
                            "draw_id": str(draw_id),
                            "draw_date": str(date)[:10],
                            "numbers": main,
                            "bonus": bonus,
                            "jackpot": 0.0,
                            "provider_id": self.provider_id,
                            "source_family": self.source_family,
                            "independence_group": self.independence_group,
                            "source_url": f"file://{path.name}",
                            "raw_payload": dict(row)
                        })
                    except Exception: pass
        else:
            raise DataError("Supported formats: .csv, .jsonl, .ndjson")
        return observations
