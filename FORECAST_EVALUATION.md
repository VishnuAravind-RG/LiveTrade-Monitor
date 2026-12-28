# Evaluating the dashboard forecast

The forecast endpoint uses the latest 60 observed closes to forecast the next close. It needs at least 77 valid observations to fit at least one training window.

## Reading the results

The scaler and LSTM are fitted on the first 80% of valid prices in chronological order. For each remaining observation the model receives the previous 60 observed prices. The model stays fixed throughout evaluation. The final next-day estimate has no observed target and is excluded from the scores.

| Field | Meaning |
| --- | --- |
| `holdout_count` | Number of historical closes scored |
| `holdout_mae` | Mean absolute difference between forecasts and actual closes, in price units |
| `previous_close_mae` | Mean absolute error from simply repeating the last observed close |
| `synthetic` | True when the app substitutes simulated history for unavailable market data |
| `confidence` | Legacy field returned as null |

Lower error is better. A model with a larger error than the previous-close baseline did worse on this period. Simulated data is for demonstrating the interface only. Neither historical score measures uncertainty about the next forecast.

## Offline checks

With the project dependencies installed, run `python -m unittest test_prediction_pipeline` from the project root. The tests use controlled inputs and model outputs to check the split, baseline, exclusion of the unknown next close, insufficient history and simulated data label. They do not train a model or contact market services.
