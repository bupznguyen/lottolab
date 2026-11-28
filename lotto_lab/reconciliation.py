from typing import List, Dict, Any

def reconcile_observations(observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    grouped = {}
    for obs in observations:
        key = (obs["game"], obs["draw_id"], obs["draw_date"])
        grouped.setdefault(key, []).append(obs)
    
    results = []
    conflicts = []
    
    for (game, draw_id, draw_date), obs_list in grouped.items():
        if not obs_list: continue
        
        first = obs_list[0]
        agree = True
        for other in obs_list[1:]:
            if other["numbers"] != first["numbers"] or other["bonus"] != first["bonus"]:
                agree = False
                break
        
        if agree:
            # Check source independence
            if len(obs_list) == 1:
                status = "VERIFIED_SINGLE_SOURCE"
            else:
                groups = {o.get("independence_group", "unknown") for o in obs_list}
                valid_groups = groups - {"unknown", "", None}
                # To be VERIFIED_MULTI_SOURCE, must have at least 2 distinct known independent groups
                # and no unknown provenance among the sources being used.
                if len(valid_groups) >= 2 and "unknown" not in groups:
                    status = "VERIFIED_MULTI_SOURCE"
                else:
                    status = "SOURCE_INDEPENDENCE_UNKNOWN"

            results.append({
                "game": game,
                "draw_id": draw_id,
                "draw_date": draw_date,
                "numbers": first["numbers"],
                "bonus": first["bonus"],
                "status": status,
                "sources": [o.get("provider_id", "") for o in obs_list],
                "independence_groups": [o.get("independence_group", "unknown") for o in obs_list]
            })
        else:
            conflicts.append({
                "game": game,
                "draw_id": draw_id,
                "draw_date": draw_date,
                "description": f"Conflict in numbers or bonus between providers: {', '.join({o.get('provider_id', '') for o in obs_list})}",
            })
            
    return {"resolved": results, "conflicts": conflicts}
