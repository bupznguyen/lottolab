"""Reproducible Research Report Exporter for LottoLab."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any

from .version import APP_VERSION

def export_experiment_report(
    experiment_data: Dict[str, Any],
    reports_dir: Path = None
) -> Path:
    """Exports a comprehensive Markdown report documenting an experiment."""
    if reports_dir is None:
        reports_dir = Path(__file__).resolve().parent.parent / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    model_id = experiment_data.get("model_id", "experiment")
    filename = f"{timestamp}_{model_id}.md"
    out_path = reports_dir / filename

    lines = [
        f"# LottoLab Research Report — {model_id}",
        "",
        f"- **App Version:** LottoLab v{APP_VERSION}",
        f"- **Timestamp UTC:** {datetime.now(timezone.utc).isoformat()}",
        f"- **Game:** {experiment_data.get('game_name', experiment_data.get('game', 'N/A'))}",
        f"- **Dataset SHA-256:** `{experiment_data.get('dataset_hash', 'N/A')}`",
        f"- **Protocol Hash:** `{experiment_data.get('protocol_hash', 'N/A')}`",
        f"- **Model Version:** `{experiment_data.get('model_version', '1.0')}`",
        f"- **Model Complexity:** {experiment_data.get('complexity', 'N/A')}",
        "",
        "## Parameters",
        "```json",
        json.dumps(experiment_data.get("parameters", {}), indent=2),
        "```",
        "",
        "## Empirical Performance",
        f"- **Test Draws:** {experiment_data.get('test_draws', 'N/A')}",
        f"- **Model Mean Hits:** {experiment_data.get('model_mean', 'N/A')}",
        f"- **Random Baseline Mean:** {experiment_data.get('random_mean', 'N/A')}",
        f"- **Delta vs Random:** {experiment_data.get('delta', 'N/A'):+.4f}" if isinstance(experiment_data.get('delta'), (int, float)) else f"- **Delta:** {experiment_data.get('delta')}",
        f"- **Paired 95% Bootstrap CI:** {experiment_data.get('ci_95', 'N/A')}",
        f"- **Rate 2+ Matches:** {experiment_data.get('rate_2plus', 'N/A')}",
        f"- **Rate 3+ Matches:** {experiment_data.get('rate_3plus', 'N/A')}",
        "",
        "## Scientific Verdict & Critique",
        f"- **Verdict:** **{experiment_data.get('verdict', 'N/A')}**",
        f"- **Critic Assessment:** {experiment_data.get('critic_summary', 'Evaluated under pre-registered protocol.')}",
        "",
        "## Critical Limitations & Epistemic Disclaimer",
        "1. Historical lottery patterns do not establish guaranteed future predictive advantage.",
        "2. An apparent historical edge may be an artifact of sample clustering, multiple testing, or dataset characteristics.",
        "3. True statistical evidence requires live forward out-of-sample validation without parameter re-tuning.",
        ""
    ]

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
