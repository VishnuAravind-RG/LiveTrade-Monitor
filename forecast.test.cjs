const { test } = require("node:test");
const assert = require("node:assert/strict");
const { compareForecast, runInference } = require("./static/forecast.js");

const sample = { ticker: "DEMO", current_price: 20, predicted_price: 21,
    holdout_mae: 1, previous_close_mae: 1.5, holdout_count: 20, synthetic: true };

test("labels simulations and compares absolute errors including zero", () => {
    const summary = compareForecast("DEMO", sample);
    console.log(summary);
    assert.match(summary, /^Simulation only.*0.500 lower/);
    assert.match(compareForecast("DEMO", {...sample, previous_close_mae: 0}), /higher/);
    assert.match(compareForecast("DEMO", {...sample, previous_close_mae: 1}), /below/);
});

test("rejects incomplete or mismatched replies", () => {
    for (const change of [{ticker:"OTHER"}, {synthetic:null}, {holdout_count:0},
                          {holdout_mae:-1}, {current_price:NaN}]) {
        assert.throws(() => compareForecast("DEMO", {...sample, ...change}));
    }
});

test("closing and reopening isolates slow replies and hides stale prices on error", async t => {
    const dialog = {showModal() { this.open = true; }, close() { this.open = false; this.onclose(); }};
    const nodes = {"ai-modal": dialog};
    global.document = { getElementById: id => nodes[id] ??= {} };
    const original = global.fetch;
    t.after(() => { global.fetch = original; delete global.document; });
    const run = () => runInference("DEMO", {stopPropagation() {}});
    let resolve;
    global.fetch = () => new Promise(done => { resolve = done; });
    const first = run();
    dialog.close();
    global.fetch = async () => ({ok:true, json:async () => sample});
    await run();
    resolve({ok:true, json:async () => ({...sample, current_price:999})});
    await first;
    assert.equal(nodes["m-cur"].textContent, "20.00");
    dialog.close();
    global.fetch = async () => ({ok:false});
    await run();
    assert.equal(nodes["m-details"].hidden, true);
    assert.match(nodes["m-status"].textContent, /retry/);
});
