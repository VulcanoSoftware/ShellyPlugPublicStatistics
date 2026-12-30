"use strict";
// Replaces the plug with made-up data, so the real page can be tried without one.
(() => {
  const wave = (i) => (Math.sin(i * 12.9898) * 43758.5453 % 1 + 1) % 1;
  const now = Date.now(), iso = (t) => new Date(t).toISOString();
  const months = [], days = [], volts = [], today = new Date();
  for (let i = 11; i >= 0; i--)
    months.push({ period: iso(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - i, 1)).slice(0, 7), kwh: +(38 + 14 * wave(i)).toFixed(2) });
  for (let i = 30; i > 0; i--) days.push({ period: iso(now - i * 864e5).slice(0, 10), kwh: +(0.7 + 1.6 * wave(i)).toFixed(2) });
  for (let i = 143; i >= 0; i--)
    volts.push({ ts: Math.floor(now / 6e5) * 600 - i * 600, v: +(233 + 3 * Math.sin(i / 15) + wave(i)).toFixed(1) });
  const settings = {
    title: "Power usage", language: "en", language_switch: true, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    theme: "auto", accent_color: "#257de0", link_url: "https://control.shelly.cloud", link_text: "", days: 30, voltage_hours: 24,
    show: { status: true, voltage: true, frequency: true, power: true, current: true, months: true, days: true, voltage_history: true, today: false },
  };
  window.fetch = async () => {
    const r = Math.random();
    return new Response(JSON.stringify({ settings, data: {
      online: true, voltage: 233 + r, frequency: 49.98 + r / 25, power: 90 + 5 * r, current: 0.4 + r / 50,
      month_kwh: months.at(-1).kwh, months, days, voltage_history: volts,
    } }));
  };
  const note = document.createElement("p");
  note.textContent = "Demo with made-up data and every option switched on / Demo met verzonnen gegevens en alle opties aan";
  note.style.cssText = "margin:0;padding:.6rem 1rem;text-align:center;background:#fbb315;color:#191919;font-weight:600";
  document.body.prepend(note);
})();
