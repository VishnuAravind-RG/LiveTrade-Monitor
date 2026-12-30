function compareForecast(symbol, data) {
    const prices = [data.current_price, data.predicted_price];
    const errors = [data.holdout_mae, data.previous_close_mae];
    if (data.ticker !== symbol || !prices.every(Number.isFinite) ||
        !errors.every(n => Number.isFinite(n) && n >= 0) ||
        !Number.isSafeInteger(data.holdout_count) || data.holdout_count < 1 ||
        typeof data.synthetic !== "boolean") {
        throw new Error("Incomplete forecast");
    }
    const delta = errors[0] - errors[1];
    const summary = Math.abs(delta) < 0.0005
        ? "MAE difference below 0.0005"
        : "Model MAE " + Math.abs(delta).toFixed(3) +
          (delta < 0 ? " lower" : " higher") + " than previous close";
    return (data.synthetic ? "Simulation only. " : "") + summary +
        " across " + data.holdout_count + " held-out closes.";
}

// Each dialog opening owns one request. Closing discards its pending result.
let currentForecast;
async function runInference(symbol, event) {
    event.stopPropagation();
    const element = id => document.getElementById(id);
    const dialog = element("ai-modal");
    if (dialog.open) return;
    const request = new AbortController();
    currentForecast?.abort();
    currentForecast = request;
    const status = element("m-status");
    const details = element("m-details");
    details.hidden = true;
    element("m-title").textContent = symbol + " forecast";
    status.textContent = "Calculating forecast… Close to stop waiting.";
    dialog.showModal();
    dialog.onclose = () => {
        if (!dialog.open) request.abort();
    };
    const timer = setTimeout(() => request.abort(), 120000);
    try {
        const response = await fetch("/api/predict/" + encodeURIComponent(symbol),
            { signal: request.signal });
        if (!response.ok) throw new Error("Forecast unavailable");
        const data = await response.json();
        if (request.signal.aborted || !dialog.open || request !== currentForecast) return;
        status.textContent = compareForecast(symbol, data);
        element("m-cur").textContent = data.current_price.toFixed(2);
        const prediction = element("m-pred");
        prediction.textContent = data.predicted_price.toFixed(2);
        prediction.className = "m-val " + (data.predicted_price > data.current_price ? "up" : "down");
        element("m-mae").textContent = data.holdout_mae.toFixed(3);
        element("m-baseline").textContent = data.previous_close_mae.toFixed(3);
        element("m-source").textContent = data.synthetic ? "Simulated prices only" : "Yahoo Finance history";
        element("m-engine").textContent = "LSTM · Mean absolute error in price units. Lower is better.";
        details.hidden = false;
    } catch {
        if (dialog.open && request === currentForecast) {
            status.textContent = "Forecast unavailable. Close and retry.";
        }
    } finally {
        clearTimeout(timer);
    }
}

if (typeof module !== "undefined") module.exports = { compareForecast, runInference };
