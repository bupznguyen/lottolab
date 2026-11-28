"""Official Vietlott Result Provider and Parser Adapter for Forward Validation.

Fetches official publication pages from vietlott.vn, parses draw numbers and dates,
validates game invariants, and produces canonical observation dictionaries with raw content hashes.
"""
from __future__ import annotations
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple

VIETLOTT_URLS = {
    "power_645": "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/645",
    "power_655": "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/655",
    "power_535": "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/535",
}

PARSER_VERSION = "1.0.0"

class VietlottValidationError(ValueError):
    """Raised when published lottery data violates mathematical game rules."""
    pass

class VietlottOfficialProvider:
    def __init__(self, timeout_sec: int = 15):
        self.timeout_sec = timeout_sec
        self.provider_id = "vietlott_official"
        self.provider_name = "Vietlott Official Portal (vietlott.vn)"
        self.source_family = "vietlott_official"
        self.independence_group = "vietlott_official_portal"
        self.is_official = True

    def fetch_latest_draw(self, game_key: str, draw_id: Optional[str] = None) -> Dict[str, Any]:
        """Fetches and parses the latest or specified official draw from Vietlott."""
        base_url = VIETLOTT_URLS.get(game_key)
        if not base_url:
            raise ValueError(f"Unsupported game key for official Vietlott provider: {game_key}")

        url = f"{base_url}?id={draw_id}" if draw_id else base_url
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8"
        }

        fetched_at_utc = datetime.now(timezone.utc).isoformat()
        req = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                status_code = resp.status
                raw_bytes = resp.read()
                html = raw_bytes.decode("utf-8", errors="replace")
        except Exception as e:
            raise ConnectionError(f"Failed to fetch official Vietlott page {url}: {e}") from e

        raw_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        parsed = self.parse_html(html, game_key)

        return {
            "game": game_key,
            "draw_id": parsed["draw_id"],
            "draw_date": parsed["draw_date"],  # YYYY-MM-DD
            "numbers": parsed["numbers"],
            "bonus": parsed["bonus"],
            "jackpot": parsed.get("jackpot", 0.0),
            "provider_id": self.provider_id,
            "provider_name": self.provider_name,
            "source_family": self.source_family,
            "independence_group": self.independence_group,
            "source_url": url,
            "fetched_at_utc": fetched_at_utc,
            "http_status": status_code,
            "raw_payload_hash": raw_sha256,
            "parser_version": PARSER_VERSION,
            "raw_payload": {
                "url": url,
                "fetched_at_utc": fetched_at_utc,
                "html_sha256": raw_sha256,
                "parsed": parsed
            }
        }

    def parse_html(self, html: str, game_key: str) -> Dict[str, Any]:
        """Parses draw number, date, and numbers from Vietlott HTML with strict validation."""
        # Pattern matching: Kỳ quay thưởng <b>#01573</b> ngày <b>09/10/2026</b>
        m = re.search(r'Kỳ quay thưởng\s*<b>#(\d{4,6})</b>\s*ngày\s*<b>(\d{2}/\d{2}/\d{4})</b>', html, re.IGNORECASE)
        if not m:
            # Fallback pattern if tags differ slightly
            m_id = re.search(r'#(\d{5})', html)
            m_date = re.search(r'(\d{2}/\d{2}/\d{4})', html)
            if not (m_id and m_date):
                raise VietlottValidationError(f"Could not locate draw id or date in Vietlott HTML for {game_key}")
            raw_id = m_id.group(1)
            raw_date = m_date.group(1)
            idx = m_id.start()
        else:
            raw_id = m.group(1)
            raw_date = m.group(2)
            idx = m.start()

        # Parse date to YYYY-MM-DD
        try:
            dt = datetime.strptime(raw_date, "%d/%m/%Y")
            iso_date = dt.strftime("%Y-%m-%d")
        except Exception as e:
            raise VietlottValidationError(f"Invalid date format: {raw_date}") from e

        # Extract number block following draw header
        block = html[idx:idx + 1500]
        ball_matches = re.findall(r'<span[^>]*class="[^"]*bong_tron[^"]*"[^>]*>(\d{1,2})</span>', block)
        if not ball_matches:
            # Fallback circle pattern
            ball_matches = re.findall(r'<span[^>]*class="[^"]*(?:circle|ball)[^"]*"[^>]*>(\d{1,2})</span>', block)

        balls = [int(b) for b in ball_matches]
        validated_main, validated_bonus = self.validate_game_numbers(game_key, balls, raw_id)

        # Parse jackpot if present in block
        jackpot = 0.0
        m_jp = re.search(r'([\d.,]+)\s*(?:đồng|VND|đ)', block, re.IGNORECASE)
        if m_jp:
            try:
                raw_jp = m_jp.group(1).replace(".", "").replace(",", "")
                jackpot = float(raw_jp)
            except Exception:
                pass

        return {
            "draw_id": raw_id,
            "draw_date": iso_date,
            "numbers": validated_main,
            "bonus": validated_bonus,
            "jackpot": jackpot
        }

    @staticmethod
    def validate_game_numbers(game_key: str, balls: List[int], draw_id: str) -> Tuple[List[int], List[int]]:
        """Strictly validates number counts, ranges, and uniqueness according to official game rules."""
        if game_key == "power_645":
            # Exactly 6 unique numbers in range 1..45, no bonus
            if len(balls) < 6:
                raise VietlottValidationError(f"Mega 6/45 draw {draw_id} returned {len(balls)} numbers; expected 6.")
            main = sorted(balls[:6])
            if len(set(main)) != 6:
                raise VietlottValidationError(f"Mega 6/45 draw {draw_id} contains duplicate numbers: {main}")
            if any(n < 1 or n > 45 for n in main):
                raise VietlottValidationError(f"Mega 6/45 draw {draw_id} numbers outside 1..45 range: {main}")
            return main, []

        elif game_key == "power_655":
            # 6 unique numbers in 1..55, plus 1 special/bonus number in 1..55
            if len(balls) < 7:
                raise VietlottValidationError(f"Power 6/55 draw {draw_id} returned {len(balls)} numbers; expected 7.")
            main = sorted(balls[:6])
            bonus = [balls[6]]
            if len(set(main)) != 6:
                raise VietlottValidationError(f"Power 6/55 draw {draw_id} contains duplicate main numbers: {main}")
            if any(n < 1 or n > 55 for n in main):
                raise VietlottValidationError(f"Power 6/55 draw {draw_id} main numbers outside 1..55 range: {main}")
            if bonus[0] < 1 or bonus[0] > 55:
                raise VietlottValidationError(f"Power 6/55 draw {draw_id} bonus number outside 1..55 range: {bonus}")
            return main, bonus

        elif game_key == "power_535":
            # 5 unique numbers in 1..35, plus 1 special number in 1..12
            if len(balls) < 6:
                raise VietlottValidationError(f"Lotto 5/35 draw {draw_id} returned {len(balls)} numbers; expected 6.")
            main = sorted(balls[:5])
            bonus = [balls[5]]
            if len(set(main)) != 5:
                raise VietlottValidationError(f"Lotto 5/35 draw {draw_id} contains duplicate main numbers: {main}")
            if any(n < 1 or n > 35 for n in main):
                raise VietlottValidationError(f"Lotto 5/35 draw {draw_id} main numbers outside 1..35 range: {main}")
            if bonus[0] < 1 or bonus[0] > 12:
                raise VietlottValidationError(f"Lotto 5/35 draw {draw_id} special number outside 1..12 range: {bonus}")
            return main, bonus

        else:
            raise ValueError(f"Unknown game key for validation: {game_key}")
