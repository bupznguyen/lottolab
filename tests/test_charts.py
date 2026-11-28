import unittest
from lotto_lab.charts import CanvasChart

class TestCharts(unittest.TestCase):
    def test_chart_class_instantiation(self):
        # Verify CanvasChart class methods exist and can be inspected without GUI display
        self.assertTrue(hasattr(CanvasChart, "draw_bar_chart"))
        self.assertTrue(hasattr(CanvasChart, "draw_line_chart"))
        self.assertTrue(hasattr(CanvasChart, "draw_histogram"))

if __name__ == '__main__':
    unittest.main()
