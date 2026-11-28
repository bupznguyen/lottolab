"""Statistical Diagnostics Engine for LottoLab research.

Evaluates empirical lottery histories against theoretical random distributions.
Controls false discovery rates using Holm-Bonferroni and emphasizes effect sizes.
"""
from __future__ import annotations
import math
from collections import Counter
from itertools import combinations
from typing import List, Dict, Any, Tuple

from .config import GAMES
from .multiple_testing import holm_bonferroni

def _wilson_hilferty_p(chi2: float, df: int) -> float:
    """Wilson-Hilferty transformation approximation for chi-square upper-tail p-value."""
    if df <= 0 or chi2 <= 0:
        return 1.0
    z = ((chi2 / df) ** (1/3) - (1 - 2/(9*df))) / math.sqrt(2/(9*df))
    # Standard normal upper tail
    p = 0.5 * math.erfc(z / math.sqrt(2))
    return max(0.0, min(1.0, p))

def _normal_two_tail_p(z: float) -> float:
    """Standard normal two-tailed p-value."""
    p = math.erfc(abs(z) / math.sqrt(2))
    return max(0.0, min(1.0, p))

class DiagnosticsSuite:
    def __init__(self, game_key: str, draws: List[Dict[str, Any]]):
        self.game_key = game_key
        self.cfg = GAMES[game_key]
        self.draws = draws
        self.n_draws = len(draws)

    def run_all(self, alpha: float = 0.05) -> Dict[str, Any]:
        """Runs the complete suite of statistical diagnostics."""
        if self.n_draws < 20:
            return {
                "sample_size": self.n_draws,
                "status": "INSUFFICIENT_SAMPLE",
                "message": "Need at least 20 draws to compute reliable diagnostics.",
                "tests": []
            }

        raw_tests = [
            self.test_number_frequency_uniformity(),
            self.test_sum_distribution(),
            self.test_odd_even_distribution(),
            self.test_low_high_distribution(),
            self.test_draw_overlap(),
            self.test_gap_distribution(),
            self.test_serial_correlation(),
            self.test_runs_distribution(),
            self.test_shannon_entropy(),
            self.test_pair_cooccurrence(),
            self.test_position_distribution(),
            self.test_rolling_chi_square(),
        ]

        # Extract p-values for multiple testing adjustment
        p_vals = []
        for t in raw_tests:
            p = t.get("p_value")
            p_vals.append(p if p is not None else 1.0)

        hb_results = holm_bonferroni(p_vals, alpha=alpha)

        tests_with_interpretation = []
        for idx, t in enumerate(raw_tests):
            hb = hb_results[idx]
            adj_p = hb["adjusted_p"]
            t["adjusted_p_value"] = round(adj_p, 5)
            t["multiple_test_adjusted_status"] = "REJECT_NULL_ANOMALY" if hb["significant"] else "FAIL_TO_REJECT_NULL"

            # Effect size and practical magnitude evaluation
            eff = t.get("effect_size", 0.0)
            raw_p = t.get("p_value")

            # A test is only labeled POSSIBLE_ANOMALY if both:
            # 1. Holm-Bonferroni adjusted p-value is significant (< alpha)
            # 2. Effect size meets minimum practical threshold (e.g. > 0.15 for standard standardized effects)
            if self.n_draws < 50:
                interp = "INSUFFICIENT_SAMPLE"
            elif hb["significant"] and abs(eff) >= 0.15:
                interp = "POSSIBLE_ANOMALY"
            else:
                interp = "CONSISTENT_WITH_RANDOM_VARIATION"

            t["interpretation"] = interp
            tests_with_interpretation.append(t)

        anomalies_count = sum(1 for t in tests_with_interpretation if t["interpretation"] == "POSSIBLE_ANOMALY")
        overall_verdict = (
            "ANOMALIES_DETECTED_FURTHER_AUDIT_REQUIRED"
            if anomalies_count > 0
            else "CONSISTENT_WITH_RANDOM_LOTTERY_PROCESS"
        )

        return {
            "game_key": self.game_key,
            "game_name": self.cfg.name,
            "sample_size": self.n_draws,
            "overall_verdict": overall_verdict,
            "anomalies_count": anomalies_count,
            "tests_conducted": len(tests_with_interpretation),
            "tests": tests_with_interpretation
        }

    def test_number_frequency_uniformity(self) -> Dict[str, Any]:
        """A. Number frequency & M. Chi-square uniformity."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        total_slots = self.n_draws * choose
        expected_per_num = total_slots / maximum

        counts = Counter()
        for d in self.draws:
            counts.update(d["numbers"])

        chi2 = sum(((counts[n] - expected_per_num) ** 2) / expected_per_num for n in range(1, maximum + 1))
        df = maximum - 1
        p_val = _wilson_hilferty_p(chi2, df)

        # Effect size: Cramer's V for goodness of fit
        cramers_v = math.sqrt(chi2 / (total_slots * (maximum - 1))) if total_slots and (maximum > 1) else 0.0

        return {
            "metric": "Number Frequency Uniformity (Chi-Square)",
            "observed": round(chi2, 3),
            "expected": round(float(df), 3),
            "sample_size": total_slots,
            "degrees_of_freedom": df,
            "effect_size": round(cramers_v, 4),
            "effect_size_type": "Cramer's V",
            "p_value": round(p_val, 5),
            "practical_magnitude": f"Max count: {max(counts.values(), default=0)}, Min count: {min((counts[n] for n in range(1, maximum+1)), default=0)} (Expected: {expected_per_num:.1f})"
        }

    def test_sum_distribution(self) -> Dict[str, Any]:
        """E. Sum distribution of drawn balls."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        # Theoretical mean and variance of sum for discrete uniform without replacement
        mu_single = (maximum + 1) / 2
        exp_sum = choose * mu_single
        var_single = (maximum ** 2 - 1) / 12
        # Finite population correction
        var_sum = choose * var_single * ((maximum - choose) / (maximum - 1)) if maximum > 1 else 1.0
        sd_sum = math.sqrt(var_sum)

        sums = [sum(d["numbers"]) for d in self.draws]
        mean_obs = sum(sums) / len(sums)
        std_err = sd_sum / math.sqrt(self.n_draws)

        z = (mean_obs - exp_sum) / std_err if std_err else 0.0
        p_val = _normal_two_tail_p(z)

        # Cohen's d
        cohens_d = (mean_obs - exp_sum) / sd_sum if sd_sum else 0.0

        return {
            "metric": "Draw Sum Mean",
            "observed": round(mean_obs, 2),
            "expected": round(exp_sum, 2),
            "sample_size": self.n_draws,
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Cohen's d",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"Observed mean {mean_obs:.1f} vs expected {exp_sum:.1f} (SD={sd_sum:.1f})"
        }

    def test_odd_even_distribution(self) -> Dict[str, Any]:
        """F. Odd/even distribution."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        total_odds = (maximum + 1) // 2
        exp_odds_per_draw = choose * (total_odds / maximum)

        odds_counts = [sum(1 for n in d["numbers"] if n % 2 == 1) for d in self.draws]
        obs_mean = sum(odds_counts) / self.n_draws

        # Variance for hypergeometric sampling
        var_odds = choose * (total_odds / maximum) * (1 - total_odds / maximum) * ((maximum - choose) / (maximum - 1))
        sd_odds = math.sqrt(max(1e-12, var_odds))
        std_err = sd_odds / math.sqrt(self.n_draws)

        z = (obs_mean - exp_odds_per_draw) / std_err if std_err else 0.0
        p_val = _normal_two_tail_p(z)
        cohens_d = (obs_mean - exp_odds_per_draw) / sd_odds if sd_odds else 0.0

        return {
            "metric": "Odd Number Count per Draw",
            "observed": round(obs_mean, 3),
            "expected": round(exp_odds_per_draw, 3),
            "sample_size": self.n_draws,
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Cohen's d",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"{obs_mean:.2f} odd balls/draw vs expected {exp_odds_per_draw:.2f}"
        }

    def test_low_high_distribution(self) -> Dict[str, Any]:
        """G. Low/high distribution."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        mid = maximum // 2
        exp_lows = choose * (mid / maximum)

        low_counts = [sum(1 for n in d["numbers"] if n <= mid) for d in self.draws]
        obs_mean = sum(low_counts) / self.n_draws

        var_lows = choose * (mid / maximum) * (1 - mid / maximum) * ((maximum - choose) / (maximum - 1))
        sd_lows = math.sqrt(max(1e-12, var_lows))
        std_err = sd_lows / math.sqrt(self.n_draws)

        z = (obs_mean - exp_lows) / std_err if std_err else 0.0
        p_val = _normal_two_tail_p(z)
        cohens_d = (obs_mean - exp_lows) / sd_lows if sd_lows else 0.0

        return {
            "metric": "Low Number Count per Draw (1..half)",
            "observed": round(obs_mean, 3),
            "expected": round(exp_lows, 3),
            "sample_size": self.n_draws,
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Cohen's d",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"{obs_mean:.2f} low balls/draw vs expected {exp_lows:.2f}"
        }

    def test_draw_overlap(self) -> Dict[str, Any]:
        """D. Draw-to-draw overlap (adjacent draw shared balls)."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        exp_overlap = (choose * choose) / maximum

        overlaps = []
        for i in range(1, self.n_draws):
            prev_s = set(self.draws[i - 1]["numbers"])
            curr_s = set(self.draws[i]["numbers"])
            overlaps.append(len(prev_s.intersection(curr_s)))

        n_pairs = len(overlaps)
        obs_mean = sum(overlaps) / n_pairs if n_pairs else 0.0

        # Hypergeometric variance for overlap
        var_ov = (choose * (maximum - choose) * choose * (maximum - choose)) / (maximum * maximum * (maximum - 1))
        sd_ov = math.sqrt(max(1e-12, var_ov))
        std_err = sd_ov / math.sqrt(n_pairs) if n_pairs else 1.0

        z = (obs_mean - exp_overlap) / std_err if std_err else 0.0
        p_val = _normal_two_tail_p(z)
        cohens_d = (obs_mean - exp_overlap) / sd_ov if sd_ov else 0.0

        return {
            "metric": "Consecutive Draw Ball Overlap",
            "observed": round(obs_mean, 4),
            "expected": round(exp_overlap, 4),
            "sample_size": n_pairs,
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Cohen's d",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"Observed mean overlap {obs_mean:.3f} vs expected {exp_overlap:.3f}"
        }

    def test_gap_distribution(self) -> Dict[str, Any]:
        """C. Gap distribution (draws between ball recurrences)."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        p_ball = choose / maximum
        exp_gap = (1 - p_ball) / p_ball  # geometric mean gap

        all_gaps = []
        for ball in range(1, maximum + 1):
            last_idx = None
            for idx, d in enumerate(self.draws):
                if ball in d["numbers"]:
                    if last_idx is not None:
                        all_gaps.append(idx - last_idx - 1)
                    last_idx = idx

        n_gaps = len(all_gaps)
        obs_gap_mean = sum(all_gaps) / n_gaps if n_gaps else 0.0

        # Geometric standard deviation: sqrt(1-p)/p
        sd_gap = math.sqrt(1 - p_ball) / p_ball
        std_err = sd_gap / math.sqrt(n_gaps) if n_gaps else 1.0

        z = (obs_gap_mean - exp_gap) / std_err if std_err else 0.0
        p_val = _normal_two_tail_p(z)
        cohens_d = (obs_gap_mean - exp_gap) / sd_gap if sd_gap else 0.0

        return {
            "metric": "Ball Recurrence Gap Mean",
            "observed": round(obs_gap_mean, 2),
            "expected": round(exp_gap, 2),
            "sample_size": n_gaps,
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Cohen's d",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"Observed average gap {obs_gap_mean:.1f} vs expected {exp_gap:.1f} draws"
        }

    def test_serial_correlation(self) -> Dict[str, Any]:
        """J. Serial correlation (Lag-1 autocorrelation of draw sums)."""
        sums = [float(sum(d["numbers"])) for d in self.draws]
        n = len(sums)
        mean_s = sum(sums) / n
        denom = sum((x - mean_s) ** 2 for x in sums)

        if denom == 0 or n < 3:
            return {
                "metric": "Serial Correlation (Lag-1 Draw Sum)",
                "observed": 0.0, "expected": 0.0, "sample_size": n,
                "effect_size": 0.0, "p_value": 1.0,
                "practical_magnitude": "Insufficient variance"
            }

        numer = sum((sums[i] - mean_s) * (sums[i - 1] - mean_s) for i in range(1, n))
        r1 = numer / denom

        # Under null hypothesis of white noise, r1 has mean -1/(n-1) and SE 1/sqrt(n)
        exp_r1 = -1.0 / (n - 1)
        se = 1.0 / math.sqrt(n)
        z = (r1 - exp_r1) / se
        p_val = _normal_two_tail_p(z)

        return {
            "metric": "Serial Correlation (Lag-1 Draw Sum)",
            "observed": round(r1, 4),
            "expected": round(exp_r1, 4),
            "sample_size": n - 1,
            "effect_size": round(r1, 4),
            "effect_size_type": "Autocorrelation r1",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"r1={r1:+.3f} (Values near 0 indicate no sequential dependence)"
        }

    def test_runs_distribution(self) -> Dict[str, Any]:
        """O. Wald-Wolfowitz runs test on draw sum above/below median."""
        sums = [sum(d["numbers"]) for d in self.draws]
        sorted_sums = sorted(sums)
        med = sorted_sums[len(sums) // 2]

        binary_seq = [1 if s >= med else 0 for s in sums]
        n1 = sum(binary_seq)
        n2 = len(binary_seq) - n1

        if n1 == 0 or n2 == 0:
            return {
                "metric": "Wald-Wolfowitz Runs Test",
                "observed": 0, "expected": 0, "sample_size": len(binary_seq),
                "effect_size": 0.0, "p_value": 1.0, "practical_magnitude": "Uniform sequence"
            }

        # Count runs
        runs = 1
        for i in range(1, len(binary_seq)):
            if binary_seq[i] != binary_seq[i - 1]:
                runs += 1

        exp_runs = 1 + (2 * n1 * n2) / (n1 + n2)
        var_runs = (2 * n1 * n2 * (2 * n1 * n2 - n1 - n2)) / (((n1 + n2) ** 2) * (n1 + n2 - 1))
        sd_runs = math.sqrt(max(1e-12, var_runs))

        z = (runs - exp_runs) / sd_runs
        p_val = _normal_two_tail_p(z)
        cohens_d = (runs - exp_runs) / sd_runs

        return {
            "metric": "Wald-Wolfowitz Runs Test (Median Split)",
            "observed": runs,
            "expected": round(exp_runs, 1),
            "sample_size": len(binary_seq),
            "effect_size": round(cohens_d, 4),
            "effect_size_type": "Standardized Run Deviation",
            "z_score": round(z, 3),
            "p_value": round(p_val, 5),
            "practical_magnitude": f"{runs} runs observed vs {exp_runs:.1f} expected"
        }

    def test_shannon_entropy(self) -> Dict[str, Any]:
        """L. Shannon entropy of ball frequency distribution."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        total_slots = self.n_draws * choose

        counts = Counter()
        for d in self.draws:
            counts.update(d["numbers"])

        probs = [counts[n] / total_slots for n in range(1, maximum + 1) if counts[n] > 0]
        obs_entropy = -sum(p * math.log2(p) for p in probs)
        max_entropy = math.log2(maximum)
        ratio = obs_entropy / max_entropy if max_entropy else 1.0

        # Deviation from maximum entropy as effect size
        diff = max_entropy - obs_entropy

        return {
            "metric": "Shannon Entropy of Number Distribution",
            "observed": round(obs_entropy, 4),
            "expected": round(max_entropy, 4),
            "sample_size": total_slots,
            "effect_size": round(diff, 4),
            "effect_size_type": "Entropy Deficit (bits)",
            "p_value": None,
            "practical_magnitude": f"{ratio*100:.2f}% of theoretical maximum entropy"
        }

    def test_pair_cooccurrence(self) -> Dict[str, Any]:
        """H. Pair frequencies goodness of fit."""
        maximum, choose = self.cfg.maximum, self.cfg.choose
        total_pairs_drawn = self.n_draws * math.comb(choose, 2)
        total_possible_pairs = math.comb(maximum, 2)
        exp_pair_count = total_pairs_drawn / total_possible_pairs

        pair_counts = Counter()
        for d in self.draws:
            for pair in combinations(sorted(d["numbers"]), 2):
                pair_counts[pair] += 1

        # Calculate Chi-square across all possible pairs
        chi2 = 0.0
        for i in range(1, maximum):
            for j in range(i + 1, maximum + 1):
                cnt = pair_counts[(i, j)]
                chi2 += ((cnt - exp_pair_count) ** 2) / exp_pair_count

        df = total_possible_pairs - 1
        p_val = _wilson_hilferty_p(chi2, df)
        cramers_v = math.sqrt(chi2 / (total_pairs_drawn * (total_possible_pairs - 1))) if total_pairs_drawn else 0.0

        return {
            "metric": "Pair Co-occurrence Uniformity (Chi-Square)",
            "observed": round(chi2, 2),
            "expected": round(float(df), 2),
            "sample_size": total_pairs_drawn,
            "degrees_of_freedom": df,
            "effect_size": round(cramers_v, 4),
            "effect_size_type": "Cramer's V",
            "p_value": round(p_val, 5),
            "practical_magnitude": f"Evaluated {total_possible_pairs} pairs; Expected per pair: {exp_pair_count:.2f}"
        }

    def test_position_distribution(self) -> Dict[str, Any]:
        """K. Position statistics (when drawn balls are sorted ascending)."""
        choose = self.cfg.choose
        maximum = self.cfg.maximum

        # Position k (1-indexed) in sorted n choose m has theoretical expected value:
        # E[X_(k)] = k * (maximum + 1) / (choose + 1)
        pos_obs = [0.0] * choose
        for d in self.draws:
            nums = sorted(d["numbers"])
            for idx in range(choose):
                pos_obs[idx] += nums[idx]

        pos_obs = [s / self.n_draws for s in pos_obs]
        pos_exp = [(k + 1) * (maximum + 1) / (choose + 1) for k in range(choose)]

        mean_abs_error = sum(abs(o - e) for o, e in zip(pos_obs, pos_exp)) / choose

        return {
            "metric": "Sorted Position Mean Deviations",
            "observed": round(mean_abs_error, 3),
            "expected": 0.0,
            "sample_size": self.n_draws * choose,
            "effect_size": round(mean_abs_error, 3),
            "effect_size_type": "Mean Absolute Position Error (balls)",
            "p_value": None,
            "practical_magnitude": f"Pos 1: {pos_obs[0]:.1f} (exp {pos_exp[0]:.1f}) .. Pos {choose}: {pos_obs[-1]:.1f} (exp {pos_exp[-1]:.1f})"
        }

    def test_rolling_chi_square(self) -> Dict[str, Any]:
        """B. Rolling frequency & N. Rolling chi-square."""
        window = 50
        if self.n_draws < window:
            return {
                "metric": "Rolling Chi-Square (Window=50)",
                "observed": 0.0, "expected": 0.0, "sample_size": self.n_draws,
                "effect_size": 0.0, "p_value": 1.0,
                "practical_magnitude": "Insufficient draws for rolling window"
            }

        maximum, choose = self.cfg.maximum, self.cfg.choose
        exp_per_num = (window * choose) / maximum
        df = maximum - 1

        chi2_values = []
        for start in range(0, self.n_draws - window + 1, 10):
            w_draws = self.draws[start : start + window]
            c = Counter()
            for d in w_draws:
                c.update(d["numbers"])
            chi = sum(((c[n] - exp_per_num) ** 2) / exp_per_num for n in range(1, maximum + 1))
            chi2_values.append(chi)

        mean_chi2 = sum(chi2_values) / len(chi2_values)
        p_val = _wilson_hilferty_p(mean_chi2, df)

        return {
            "metric": "Rolling Chi-Square Mean (Window=50)",
            "observed": round(mean_chi2, 2),
            "expected": round(float(df), 2),
            "sample_size": len(chi2_values),
            "effect_size": round((mean_chi2 - df) / math.sqrt(2 * df), 3) if df > 0 else 0.0,
            "effect_size_type": "Standardized Chi2 Deviation",
            "p_value": round(p_val, 5),
            "practical_magnitude": f"{len(chi2_values)} windows evaluated; Max chi2={max(chi2_values, default=0):.1f}"
        }
