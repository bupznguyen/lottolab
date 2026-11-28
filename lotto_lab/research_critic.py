"""Deterministic Rule-Based Research Critic for LottoLab.

Applies pre-registered methodological safeguards to evaluate experimental results,
flagging overfitting, multiple testing hazards, and methodology failures.
No external LLM or speculative claims.
"""
from __future__ import annotations
from typing import Dict, Any, List

class ResearchCritic:
    """Evaluates empirical results against conservative scientific rules."""

    @staticmethod
    def audit_experiment(
        dataset_size: int,
        test_draws: int,
        delta: float,
        ci_95: List[float],
        model_complexity: str,
        attempts_count: int,
        negative_control_passed: bool = True,
        leakage_detected: bool = False,
        rolling_positive_pct: float = 0.5
    ) -> Dict[str, Any]:
        flags: List[str] = []
        recommendations: List[str] = []

        # Rule 1: Leakage Check
        if leakage_detected:
            return {
                "verdict": "CRITICAL_INVALID_RESULT",
                "risk_level": "FATAL",
                "flags": ["LEAKAGE_RISK"],
                "explanation": "Target outcomes or future metadata leaked into the training window. Result is invalid."
            }

        # Rule 2: Negative Control Failure
        if not negative_control_passed:
            return {
                "verdict": "METHODOLOGY_FAILURE",
                "risk_level": "FATAL",
                "flags": ["NEGATIVE_CONTROL_ANOMALY"],
                "explanation": "Negative controls (fixed ticket or random hash) displayed false positive edge. Baseline or evaluation code has bugs."
            }

        # Rule 3: Sample Size Check
        if test_draws < 50:
            flags.append("INSUFFICIENT_SAMPLE")
            recommendations.append("Increase out-of-sample test draws to >= 50 before evaluating statistical claims.")

        # Rule 4: Multiple Testing Inflation Risk
        if attempts_count > 5:
            flags.append("MULTIPLE_TESTING_RISK")
            recommendations.append(f"{attempts_count} experiments attempted. Uncorrected p-values or confidence intervals suffer from multiple-testing inflation.")

        # Rule 5: Model Complexity Check
        if "High" in model_complexity:
            flags.append("OVERFIT_RISK")
            recommendations.append("High-complexity model prone to fitting historical lottery noise.")

        # Rule 6: Rolling Chunk Stability
        if rolling_positive_pct < 0.40 or rolling_positive_pct > 0.90:
            if rolling_positive_pct < 0.40:
                flags.append("UNSTABLE_EDGE")
                recommendations.append("Edge appears in fewer than 40% of rolling chunks; likely an isolated temporal cluster.")

        # Rule 7: Confidence Interval Zero Crossing
        ci_low, ci_high = ci_95[0], ci_95[1]
        if ci_low <= 0 and ci_high >= 0:
            verdict = "NO_DETECTED_EDGE"
            summary = "Confidence interval spans zero. Performance is statistically indistinguishable from random baseline."
        elif ci_high < 0:
            verdict = "UNDERPERFORMS_RANDOM"
            summary = "Model performs worse than pure random selection."
        elif ci_low > 0:
            if flags:
                verdict = "POTENTIAL_OVERFIT_CANDIDATE"
                summary = "Positive delta observed, but methodology flags present. Do not treat as proven predictive edge."
            else:
                verdict = "ROBUST_CANDIDATE"
                summary = "Pre-registered criteria met with no major methodology flags. Requires forward live testing."
        else:
            verdict = "INSUFFICIENT_SAMPLE"
            summary = "Cannot establish statistical verdict."

        return {
            "verdict": verdict,
            "flags": flags,
            "summary": summary,
            "recommendations": recommendations,
            "attempts_audited": attempts_count,
            "critic_version": "1.0-deterministic"
        }
