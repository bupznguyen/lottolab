"""Multiple testing adjustments (Holm-Bonferroni) using standard library."""
from typing import List, Dict, Any

def holm_bonferroni(p_values: List[float], alpha: float = 0.05) -> List[Dict[str, Any]]:
    """Applies the Holm-Bonferroni step-down procedure to control Family-Wise Error Rate (FWER).
    
    Args:
        p_values: List of raw p-values.
        alpha: Overall significance level (default: 0.05).
        
    Returns:
        List of dicts containing original_index, raw_p, adjusted_p, significant (bool).
    """
    m = len(p_values)
    if m == 0:
        return []
    
    # Sort indices by raw p-value
    indexed_p = sorted(enumerate(p_values), key=lambda x: x[1])
    
    results = [None] * m
    running_max = 0.0
    reject = True
    
    for rank, (orig_idx, p_val) in enumerate(indexed_p, 1):
        # Step-down threshold
        threshold = alpha / (m - rank + 1)
        
        # Holm adjusted p-value
        unclamped_adj = (m - rank + 1) * p_val
        running_max = max(running_max, unclamped_adj)
        adj_p = min(1.0, max(p_val, running_max))
        
        if reject and p_val <= threshold:
            sig = True
        else:
            sig = False
            reject = False
            
        results[orig_idx] = {
            "original_index": orig_idx,
            "rank": rank,
            "raw_p": p_val,
            "threshold": threshold,
            "adjusted_p": adj_p,
            "significant": sig
        }
        
    return results
