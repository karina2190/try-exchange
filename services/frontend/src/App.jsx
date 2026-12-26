import React, { useEffect, useState, useCallback } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

export default function App() {
  const [rates, setRates] = useState([]);
  const [orders, setOrders] = useState([]);
  const [versionInfo, setVersionInfo] = useState({
    version: "v1.0.0",
    artificial_latency_ms: 0,
  });
  const [amount, setAmount] = useState("100");
  const [submitting, setSubmitting] = useState(false);
  const [lastResponseMs, setLastResponseMs] = useState(null);
  const [error, setError] = useState("");

  const fetchData = useCallback(async () => {
    try {
      const [ratesRes, ordersRes, versionRes] = await Promise.all([
        fetch("/api/rates/live?limit=40"),
        fetch("/api/orders?limit=25"),
        fetch("/api/version"),
      ]);

      if (ratesRes.ok) {
        const ratesData = await ratesRes.json();
        setRates(
          ratesData.map((r) => ({
            ...r,
            time: new Date(r.created_at).toLocaleTimeString(),
          })),
        );
      }
      if (ordersRes.ok) {
        setOrders(await ordersRes.json());
      }
      if (versionRes.ok) {
        setVersionInfo(await versionRes.json());
      }
      setError("");
    } catch {
      setError("Unable to reach TRY Exchange API.");
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 2000);
    return () => clearInterval(interval);
  }, [fetchData]);

  const placeOrder = async (orderType) => {
    const parsedAmount = parseFloat(amount);
    if (isNaN(parsedAmount) || parsedAmount <= 0) {
      setError("Please enter a valid positive EUR amount.");
      return;
    }

    setSubmitting(true);
    setError("");
    const t0 = performance.now();

    try {
      const res = await fetch("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ order_type: orderType, amount: parsedAmount }),
      });
      const elapsed = Math.round(performance.now() - t0);
      setLastResponseMs(elapsed);

      if (!res.ok) {
        throw new Error(`Order failed with status ${res.status}`);
      }
      await fetchData();
    } catch (err) {
      setError(err.message || "Failed to place order.");
    } finally {
      setSubmitting(false);
    }
  };

  const currentRate = rates.length > 0 ? rates[rates.length - 1].rate : null;
  const prevRate =
    rates.length > 1 ? rates[rates.length - 2].rate : currentRate;
  const delta = currentRate && prevRate ? currentRate - prevRate : 0;
  const isUp = delta >= 0;
  const isUpgraded = versionInfo.version !== "v1.0.0";

  return (
    <div className="container">
      <header className="header">
        <div>
          <h1>TRY Exchange Simulator</h1>
          <p className="subtitle">
            Live EUR / TRY Market Feed & Order Execution
          </p>
        </div>
        <div className="badges">
          <span
            className={`badge ${isUpgraded ? "badge-upgrade" : "badge-version"}`}
          >
            API {versionInfo.version}
          </span>
          {versionInfo.artificial_latency_ms > 0 && (
            <span className="badge badge-alert">
              CRISIS MODE (+{versionInfo.artificial_latency_ms}ms)
            </span>
          )}
        </div>
      </header>

      {error && <div className="error-banner">{error}</div>}

      <div className="grid">
        <section className="card chart-card">
          <div className="card-header">
            <div>
              <span className="label">LIVE PAIR</span>
              <h2>EUR / TRY</h2>
            </div>
            <div className="ticker">
              <span className="price">
                {currentRate ? currentRate.toFixed(4) : "Loading..."}
              </span>
              {currentRate && (
                <span className={`delta ${isUp ? "up" : "down"}`}>
                  {isUp ? "▲" : "▼"} {Math.abs(delta).toFixed(4)}
                </span>
              )}
            </div>
          </div>

          <div className="chart-wrapper">
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={rates}>
                <defs>
                  <linearGradient id="rateGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="time"
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                  width={55}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    border: "1px solid #334155",
                    borderRadius: "8px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="rate"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  fill="url(#rateGradient)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="card order-card">
          <h2>Place Exchange Order</h2>
          <label className="input-label" htmlFor="amount">
            Amount (EUR)
          </label>
          <input
            id="amount"
            type="number"
            min="1"
            step="10"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="input"
          />

          <div className="estimate">
            Estimated Total:{" "}
            <strong>
              {currentRate && !isNaN(parseFloat(amount))
                ? (parseFloat(amount) * currentRate).toFixed(2)
                : "0.00"}{" "}
              TRY
            </strong>
          </div>

          <div className="actions">
            <button
              className="btn btn-buy"
              disabled={submitting}
              onClick={() => placeOrder("BUY")}
            >
              {submitting ? "Processing..." : "BUY TRY"}
            </button>
            <button
              className="btn btn-sell"
              disabled={submitting}
              onClick={() => placeOrder("SELL")}
            >
              {submitting ? "Processing..." : "SELL TRY"}
            </button>
          </div>

          {lastResponseMs !== null && (
            <div
              className={`latency-box ${
                lastResponseMs > 500 ? "latency-slow" : "latency-ok"
              }`}
            >
              Last API execution time: <strong>{lastResponseMs} ms</strong>{" "}
              {lastResponseMs > 500
                ? "(SLO > 500ms breached!)"
                : "(within SLO)"}
            </div>
          )}
        </section>
      </div>

      <section className="card history-card">
        <h2>Order History ({orders.length})</h2>
        {orders.length === 0 ? (
          <p className="empty">
            No orders placed yet. Submit your first trade above.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Type</th>
                  <th>Amount (EUR)</th>
                  <th>Rate (EUR/TRY)</th>
                  <th>Total (TRY)</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.id}>
                    <td>#{o.id}</td>
                    <td>
                      <span
                        className={`pill ${o.order_type === "BUY" ? "pill-buy" : "pill-sell"}`}
                      >
                        {o.order_type}
                      </span>
                    </td>
                    <td>{o.amount.toFixed(2)} EUR</td>
                    <td>{o.rate_at_execution.toFixed(4)}</td>
                    <td>{o.total_try.toFixed(2)} TRY</td>
                    <td>{new Date(o.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
