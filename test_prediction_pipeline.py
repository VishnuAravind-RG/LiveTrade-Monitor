"""Offline checks for the prediction pipeline. No network or TensorFlow required."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import ml_model


class PredictionTests(unittest.TestCase):
    @patch.object(ml_model, '_build_and_run_lstm')
    @patch.object(ml_model, 'get_stock_data')
    def test_time_split_and_error(self, history, predict):
        history.return_value = pd.DataFrame({'Close': np.arange(100.)})

        def model(x, y, query):
            self.assertEqual(x.shape, (20, 60, 1))
            self.assertEqual(query.shape, (21, 60, 1))
            self.assertAlmostEqual(y[-1], 1.0)
            self.assertAlmostEqual(query[0, -1, 0], 1.0)
            self.assertAlmostEqual(query[-1, -1, 0], 99 / 79)
            # Perfect historical predictions and an unrelated next-day estimate.
            return np.r_[np.arange(80, 100), 150].reshape(-1, 1) / 79

        predict.side_effect = model
        result = ml_model.predict_next_day('TEST')
        self.assertEqual(result['holdout_count'], 20)
        self.assertAlmostEqual(result['holdout_mae'], 0)
        self.assertEqual(result['previous_close_mae'], 1)
        self.assertEqual(result['predicted_price'], 150)
        self.assertIsNone(result['confidence'])
        self.assertFalse(result['synthetic'])

    @patch.object(ml_model, '_build_and_run_lstm')
    @patch.object(ml_model, 'get_stock_data')
    def test_short_history(self, history, predict):
        history.return_value = pd.DataFrame({'Close': np.arange(76.)})
        self.assertIsNone(ml_model.predict_next_day('TEST'))
        predict.assert_not_called()

    @patch.object(ml_model, '_history', side_effect=OSError('offline'))
    @patch.object(ml_model, '_build_and_run_lstm')
    def test_fallback_is_labeled(self, predict, ticker):
        predict.side_effect = lambda x, y, query: query[:, -1, :]
        first = ml_model.get_stock_data("TEST")
        np.testing.assert_array_equal(first.Close, ml_model.get_stock_data("TEST").Close)
        self.assertTrue(ml_model.predict_next_day('TEST')['synthetic'])


if __name__ == '__main__':
    unittest.main()
