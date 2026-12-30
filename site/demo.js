"use strict";
// Replaces the plug with made-up data, so the real page can be tried without one.
(() => {
  const wave = (i) => (Math.sin(i * 12.9898) * 43758.5453 % 1 + 1) % 1;
  const round = (v, digits) => +v.toFixed(digits);
  const now = Date.now(), today = new Date(), iso = (t) => new Date(t).toISOString();
  const list = (n, make) => Array.from({ length: n }, (_, i) => make(n - 1 - i)); // the oldest first
  const points = (digits, value) => list(144, (i) => ({ ts: Math.floor(now / 6e5) * 600 - i * 600, v: round(value(i), digits) }));
  const days = list(30, (i) => ({ period: iso(now - (i + 1) * 864e5).slice(0, 10), kwh: round(0.7 + 1.6 * wave(i), 2) }));
  const months = list(12, (i) => ({ period: iso(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - i, 1)).slice(0, 7), kwh: round(38 + 14 * wave(i), 2) }));
  const year = today.getUTCFullYear(), month = months.at(-1).kwh;
  const highest = days.reduce((a, b) => b.kwh > a.kwh ? b : a);
  const watts = (i) => 20 + 60 * wave(Math.floor(i / 5)) + (i % 40 < 6 ? 900 : 0);
  const fixed = {
    voltage_range: { low: 228.4, high: 238.9 }, peak_power: 1043.2, meter_total: 1284.31,
    monthly_usage: { this_month: month, months }, usage_today: 1.12, usage_yesterday: days.at(-1).kwh,
    usage_last_7_days: round(days.slice(-7).reduce((sum, d) => sum + d.kwh, 0), 2), usage_last_month: months.at(-2).kwh,
    usage_year: 431.6, usage_total: 1210.4, average_day: 1.48, highest_day: highest, month_forecast: round(month * 1.1, 2), month_comparison: -8,
    cost_today: 0.34, cost_month: round(month * 0.3, 2), cost_year: 129.48, cost_total: 363.12, co2_month: round(month * 0.15, 2), co2_year: 64.74,
    voltage_history: points(1, (i) => 233 + 3 * Math.sin(i / 15) + wave(i)), frequency_history: points(3, (i) => 49.97 + 0.06 * wave(i)),
    power_history: points(1, watts), current_history: points(3, (i) => watts(i) / 225),
    hourly_usage: list(48, (i) => ({ period: Math.floor(now / 36e5) * 3600 - i * 3600, kwh: round(0.02 + 0.12 * wave(i), 3) })),
    daily_usage: days, weekday_usage: list(7, (i) => ({ period: 6 - i, kwh: round(1.1 + 0.8 * wave(i), 2) })),
    yearly_usage: [{ period: String(year - 2), kwh: 318.2 }, { period: String(year - 1), kwh: 460.6 }, { period: String(year), kwh: 431.6 }],
    wifi_signal: -58, cloud_connected: true, free_memory: 47, measuring_since: `${year - 2}-04-12`, firmware: "2.2.1", update_available: "",
  };
  const live = () => {
    const r = Math.random(), voltage = 233 + r, live_current = 0.4 + r / 50, apparent_power = voltage * live_current;
    return {
      status: true, voltage, frequency: 49.98 + r / 25, live_current, apparent_power, live_power: apparent_power * 0.96, power_factor: 0.96,
      last_reading: Math.floor(Date.now() / 1000), uptime: 1060000 + (Date.now() - now) / 1000,
    };
  };
  const show = Object.fromEntries([...Object.keys(fixed), ...Object.keys(live())].map((key) => [key, true]));
  show.include_today = false;
  const settings = {
    title: "Power usage", language: "en", language_switch: true, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    theme: "auto", accent_color: "#257de0", link_url: "https://control.shelly.cloud", link_text: "",
    days: 30, hours: 48, voltage_hours: 24, currency: "EUR", show,
  };
  window.fetch = async () => new Response(JSON.stringify({ settings, data: { ...fixed, ...live() } }));
  const note = document.createElement("p");
  note.textContent = "Demo with made-up data and every option switched on / Demo met verzonnen gegevens en alle opties aan";
  note.style.cssText = "margin:0;padding:.6rem 1rem;text-align:center;background:#fbb315;color:#191919;font-weight:600";
  document.body.prepend(note);
})();
