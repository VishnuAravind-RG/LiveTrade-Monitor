import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
import os
import datetime
import logging

logger = logging.getLogger(__name__)

# TensorFlow is NOT imported at module level.
#
# WHY: On Railway (and any cloud runner), importing tensorflow at the top of
# the file means gunicorn workers crash during the *import phase* of app.py,
# before Flask is even constructed — resulting in a silent 503 with zero logs.
#
# The lazy import below means only the /api/predict route is affected if TF
# has a problem. Every other route in app.py keeps working normally.

def _build_and_run_lstm(x_train, y_train, x_test):
    """Isolated function so TF is imported only when actually needed."""
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    try:
        from tensorflow.keras.models import Sequential #type:ignore
        from tensorflow.keras.layers import LSTM, Dense#type:ignore
    except ImportError as e:
        raise RuntimeError(f"TensorFlow not available: {e}")

    model = Sequential()
    model.add(LSTM(50, return_sequences=False, input_shape=(x_train.shape[1], 1)))
    model.add(Dense(25))
    model.add(Dense(1))
    model.compile(optimizer='adam', loss='mean_squared_error')
    model.fit(x_train, y_train, batch_size=32, epochs=1, verbose=0)
    return model.predict(x_test, verbose=0)


def _history(ticker):
    import yfinance as yf
    return yf.Ticker(ticker).history(period="2y")


def get_stock_data(ticker):
    try:
        df = _history(ticker)
        if df.empty:
            raise ValueError("Insufficient data — likely rate limited")
        return df
    except Exception as e:
        logger.warning(f"yfinance failed for {ticker} ({e}), using synthetic data.")
        dates = pd.date_range(end=datetime.datetime.today(), periods=500)
        base_price = 1000 if 'USD' not in ticker else 50000
        prices = (
            np.linspace(base_price * 0.8, base_price * 1.2, 500)
            + np.random.default_rng(42).normal(0, base_price * 0.02, 500)
        )
        demo = pd.DataFrame({'Close': prices}, index=dates)
        demo.attrs['synthetic'] = True
        return demo


def predict_next_day(ticker):
    """
    Returns a prediction dict or None on failure.
    TensorFlow is imported inside _build_and_run_lstm() — never at module load.
    """
    try:
        df = get_stock_data(ticker)
        values = pd.to_numeric(df['Close'], errors='coerce').dropna().to_numpy(dtype=float)
        sequence_length = 60
        split = int(len(values) * 0.8)
        if split <= sequence_length or not np.isfinite(values).all():
            raise ValueError('Need at least 77 valid closing prices')

        # Fit only on the training prefix. Each target sees the preceding
        # 60 observed closes, never its own price or any later observation.
        scaler = MinMaxScaler().fit(values[:split, None])
        scaled = scaler.transform(values[:, None]).ravel()
        windows = np.array([scaled[i-sequence_length:i]
                            for i in range(sequence_length, len(values) + 1)])[:, :, None]
        n_train = split - sequence_length
        # The last window predicts tomorrow and has no known target yet.
        outputs = _build_and_run_lstm(windows[:n_train], scaled[sequence_length:split],
                                      windows[n_train:])
        predictions = scaler.inverse_transform(outputs).ravel()
        actual = values[split:]
        if len(predictions) != len(actual) + 1 or not np.isfinite(predictions).all():
            raise ValueError('Invalid model output')
        mae = np.mean(np.abs(predictions[:-1] - actual))
        baseline = np.mean(np.abs(values[split-1:-1] - actual))
        return {
            "ticker": ticker,
            "current_price": round(float(values[-1]), 2),
            "predicted_price": round(float(predictions[-1]), 2),
            "confidence": None,  # Retain the legacy key without inventing a probability.
            "holdout_mae": float(mae),
            "previous_close_mae": float(baseline),
            "holdout_count": len(actual),
            "synthetic": bool(df.attrs.get('synthetic', False)),
            "model_used": "LSTM"
        }
    except Exception as e:
        logger.error(f"predict_next_day failed for {ticker}: {e}")
        return None