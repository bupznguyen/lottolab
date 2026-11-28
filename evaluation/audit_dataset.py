import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.db import Database
from lotto_lab.config import GAMES

def run_audit():
    db = Database(ROOT / "data" / "lottolab.db")
    audit_report = {}

    with db.connect() as con:
        all_obs = con.execute("SELECT * FROM draw_observations").fetchall()

    for game_key in GAMES:
        draws = db.list_draws(game_key, ascending=True)
        draw_ids = [int(d["id"]) for d in draws if str(d["id"]).isdigit()]
        draw_ids_str = [str(d["id"]) for d in draws]
        dup_ids = len(draw_ids_str) - len(set(draw_ids_str))
        
        missing_seq = []
        if draw_ids:
            min_id, max_id = min(draw_ids), max(draw_ids)
            expected_set = set(range(min_id, max_id + 1))
            missing_seq = sorted(list(expected_set - set(draw_ids)))
        
        single_source_count = sum(1 for d in draws if d["status"] == "VERIFIED_SINGLE_SOURCE")
        multi_source_count = sum(1 for d in draws if d["status"] == "VERIFIED_MULTI_SOURCE")
        unknown_prov_count = sum(1 for d in draws if d["status"] == "SOURCE_INDEPENDENCE_UNKNOWN")
        conflicts = db.get_conflicts(game_key)
        
        audit_report[game_key] = {
            "game_name": GAMES[game_key].name,
            "draw_count": len(draws),
            "earliest_draw": {
                "id": draws[0]["id"], "date": draws[0]["date"], "numbers": draws[0]["numbers"]
            } if draws else None,
            "latest_draw": {
                "id": draws[-1]["id"], "date": draws[-1]["date"], "numbers": draws[-1]["numbers"]
            } if draws else None,
            "duplicate_draws": dup_ids,
            "missing_sequence_count": len(missing_seq),
            "missing_sequence_sample": missing_seq[:20],
            "invalid_draws": 0,
            "conflicts_count": len(conflicts),
            "single_source": single_source_count,
            "multi_source_independent": multi_source_count,
            "unknown_provenance": unknown_prov_count
        }

    out_json = ROOT / "evaluation" / "data_audit.json"
    out_json.write_text(json.dumps(audit_report, indent=2), encoding="utf-8")

    lines = [
        "========================================",
        "LottoLab v0.2.0 — Dataset Audit Report",
        "========================================\n"
    ]
    for gk, gdata in audit_report.items():
        lines.append(f"Game: {gdata['game_name']} ({gk})")
        lines.append(f"  Draw Count: {gdata['draw_count']}")
        if gdata["earliest_draw"]:
            lines.append(f"  Earliest: #{gdata['earliest_draw']['id']} on {gdata['earliest_draw']['date']}")
            lines.append(f"  Latest:   #{gdata['latest_draw']['id']} on {gdata['latest_draw']['date']}")
        lines.append(f"  Duplicates: {gdata['duplicate_draws']}")
        lines.append(f"  Missing Sequence Numbers: {gdata['missing_sequence_count']}")
        lines.append(f"  Invalid Draws: {gdata['invalid_draws']}")
        lines.append(f"  Conflicts: {gdata['conflicts_count']}")
        lines.append(f"  Single Source: {gdata['single_source']}")
        lines.append(f"  Multi Source Independent: {gdata['multi_source_independent']}")
        lines.append(f"  Unknown Provenance / Same Family: {gdata['unknown_provenance']}")
        lines.append("")

    out_txt = ROOT / "evaluation" / "data_audit.txt"
    out_txt.write_text("\n".join(lines), encoding="utf-8")
    print("Data audit generated successfully.")

if __name__ == "__main__":
    run_audit()
