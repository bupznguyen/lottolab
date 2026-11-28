"""Reusable Pure Tkinter Canvas Chart Engine for LottoLab.

Draws line charts, bar charts, histograms, confidence interval bands,
and scatter plots without matplotlib or external dependencies.
"""
from __future__ import annotations
import math
import tkinter as tk
from typing import List, Tuple, Optional, Dict, Any

class CanvasChart:
    """Helper for rendering professional statistical charts on a Tkinter Canvas."""

    def __init__(self, canvas: tk.Canvas, margin: int = 40):
        self.canvas = canvas
        self.margin = margin

    def _get_dimensions(self) -> Tuple[int, int]:
        self.canvas.update_idletasks()
        w = max(self.canvas.winfo_width(), 600)
        h = max(self.canvas.winfo_height(), 300)
        return w, h

    def clear(self):
        self.canvas.delete("all")

    def draw_bar_chart(
        self,
        values: List[float],
        labels: Optional[List[str]] = None,
        title: str = "",
        x_label: str = "",
        y_label: str = "",
        bar_color: str = "#2b5b84",
        highlight_idx: Optional[int] = None
    ):
        """Draws a clean vertical bar chart."""
        self.clear()
        w, h = self._get_dimensions()
        m = self.margin

        plot_w = w - 2 * m
        plot_h = h - 2 * m

        # Title
        if title:
            self.canvas.create_text(w / 2, m / 2, text=title, font=("Segoe UI", 11, "bold"), fill="#222")

        if not values:
            self.canvas.create_text(w / 2, h / 2, text="No data available", fill="#777")
            return

        max_v = max(values) if max(values) > 0 else 1.0
        n_bars = len(values)
        bar_w = plot_w / n_bars

        # Axes
        self.canvas.create_line(m, h - m, w - m, h - m, fill="#888", width=1)
        self.canvas.create_line(m, m, m, h - m, fill="#888", width=1)

        # Y Axis labels
        for step in [0.0, 0.5, 1.0]:
            y_val = step * max_v
            y_pos = (h - m) - (step * plot_h)
            self.canvas.create_line(m - 4, y_pos, m, y_pos, fill="#888")
            self.canvas.create_text(m - 8, y_pos, text=f"{y_val:.1f}", anchor="e", font=("Segoe UI", 8), fill="#555")

        # Bars
        for i, val in enumerate(values):
            x0 = m + i * bar_w + max(1, bar_w * 0.1)
            x1 = m + (i + 1) * bar_w - max(1, bar_w * 0.1)
            bar_height = (val / max_v) * plot_h
            y0 = (h - m) - bar_height
            y1 = h - m

            color = "#c0392b" if (highlight_idx is not None and i == highlight_idx) else bar_color
            self.canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

            # X labels if not too crowded
            if labels and i < len(labels) and (n_bars <= 25 or i % (n_bars // 15) == 0):
                self.canvas.create_text((x0 + x1) / 2, h - m + 12, text=str(labels[i]), font=("Segoe UI", 7), fill="#444")

    def draw_line_chart(
        self,
        y_values: List[float],
        x_values: Optional[List[float]] = None,
        ci_lower: Optional[List[float]] = None,
        ci_upper: Optional[List[float]] = None,
        reference_y: Optional[float] = None,
        title: str = "",
        x_label: str = "",
        y_label: str = "",
        line_color: str = "#1f77b4"
    ):
        """Draws a line chart with optional confidence interval band and reference zero-line."""
        self.clear()
        w, h = self._get_dimensions()
        m = self.margin
        plot_w = w - 2 * m
        plot_h = h - 2 * m

        if title:
            self.canvas.create_text(w / 2, m / 2, text=title, font=("Segoe UI", 11, "bold"), fill="#222")

        if not y_values or len(y_values) < 2:
            self.canvas.create_text(w / 2, h / 2, text="Insufficient line points", fill="#777")
            return

        all_y = list(y_values)
        if ci_lower: all_y.extend(ci_lower)
        if ci_upper: all_y.extend(ci_upper)
        if reference_y is not None: all_y.append(reference_y)

        min_y, max_y = min(all_y), max(all_y)
        range_y = max_y - min_y if max_y != min_y else 1.0

        n = len(y_values)
        xs = [m + (i / (n - 1)) * plot_w for i in range(n)]

        def to_y(val):
            return (h - m) - ((val - min_y) / range_y) * plot_h

        # Axes & Grid
        self.canvas.create_line(m, h - m, w - m, h - m, fill="#888", width=1)
        self.canvas.create_line(m, m, m, h - m, fill="#888", width=1)

        # Reference line (e.g. y=0 or random baseline)
        if reference_y is not None:
            ref_pos = to_y(reference_y)
            self.canvas.create_line(m, ref_pos, w - m, ref_pos, fill="#e74c3c", dash=(4, 3), width=1)
            self.canvas.create_text(w - m + 5, ref_pos, text=f"ref={reference_y:.2f}", anchor="w", font=("Segoe UI", 7), fill="#e74c3c")

        # Confidence Interval Band (polygon)
        if ci_lower and ci_upper and len(ci_lower) == n and len(ci_upper) == n:
            band_pts = []
            for i in range(n):
                band_pts.extend([xs[i], to_y(ci_upper[i])])
            for i in reversed(range(n)):
                band_pts.extend([xs[i], to_y(ci_lower[i])])
            self.canvas.create_polygon(band_pts, fill="#d0e1f9", outline="")

        # Line plot
        for i in range(n - 1):
            self.canvas.create_line(xs[i], to_y(y_values[i]), xs[i + 1], to_y(y_values[i + 1]), fill=line_color, width=2)

        # Labels
        self.canvas.create_text(m - 8, to_y(max_y), text=f"{max_y:.2f}", anchor="e", font=("Segoe UI", 8), fill="#555")
        self.canvas.create_text(m - 8, to_y(min_y), text=f"{min_y:.2f}", anchor="e", font=("Segoe UI", 8), fill="#555")

    def draw_histogram(
        self,
        values: List[float],
        bins: int = 15,
        title: str = "",
        x_label: str = ""
    ):
        """Bins continuous data and renders a histogram."""
        if not values:
            self.clear()
            return
        min_v, max_v = min(values), max(values)
        if min_v == max_v:
            max_v += 1.0

        bin_w = (max_v - min_v) / bins
        counts = [0] * bins

        for v in values:
            b = int((v - min_v) / bin_w)
            if b >= bins:
                b = bins - 1
            counts[b] += 1

        labels = [f"{min_v + i*bin_w:.1f}" for i in range(bins)]
        self.draw_bar_chart(counts, labels=labels, title=title, x_label=x_label, y_label="Frequency")
