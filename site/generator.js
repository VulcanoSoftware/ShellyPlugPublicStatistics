"use strict";
// Builds config.yml. This file has no page code, so the tests can use it too.
(() => {
  const HOST = "^[A-Za-z0-9.\\-]+(:[0-9]+)?$";
  // name, default, options, [English label, English help], [Dutch label, Dutch help]
  const GROUPS = [
    { id: "basics", title: ["Basics", "Basis"], fields: [
      ["plug.host", "", { required: true, pattern: HOST, placeholder: "192.168.1.50" },
        ["IP address of the plug", "In the Shelly app: open the plug, then Settings → Device information."],
        ["IP-adres van de plug", "In de Shelly-app: open de plug en ga naar Instellingen → Apparaatinformatie."]],
      ["plug.password", "", { type: "password" },
        ["Password of the plug", "Only if you set one on the plug itself. This is not your Shelly account password."],
        ["Wachtwoord van de plug", "Alleen als je er een op de plug zelf hebt ingesteld. Dit is niet het wachtwoord van je Shelly-account."]],
      ["title", "Power usage", { required: true },
        ["Page title", "Visitors see this at the top."], ["Titel van de pagina", "Dit zien bezoekers bovenaan."]],
      ["language", "en", { choices: [["en", "English", "English"], ["nl", "Nederlands", "Nederlands"]] },
        ["Language of the page", ""], ["Taal van de pagina", ""]],
      ["timezone", "Europe/Brussels", { required: true, list: "timezones" },
        ["Time zone", "Decides when a new day starts."], ["Tijdzone", "Bepaalt wanneer een nieuwe dag begint."]],
    ] },
    { id: "live", shows: true, title: ["Now", "Nu"], fields: [
      ["public.status", true, {}, ["Online or offline", ""], ["Online of offline", ""]],
      ["public.voltage", true, {}, ["Mains voltage", ""], ["Netspanning", ""]],
      ["public.frequency", true, {}, ["Mains frequency", ""], ["Netfrequentie", ""]],
      ["public.voltage_range", false, {}, ["Lowest and highest voltage", ""], ["Laagste en hoogste spanning", ""]],
      ["public.last_reading", false, {}, ["Time of the last measurement", ""], ["Tijd van de laatste meting", ""]],
      ["public.live_power", false, { sensitive: true }, ["Live power", "Can show whether someone is home right now."], ["Live vermogen", "Kan tonen of er nu iemand thuis is."]],
      ["public.live_current", false, { sensitive: true }, ["Live current", "Can show whether someone is home right now."], ["Live stroom", "Kan tonen of er nu iemand thuis is."]],
      ["public.apparent_power", false, { sensitive: true }, ["Apparent power", "Can show whether someone is home right now."], ["Schijnbaar vermogen", "Kan tonen of er nu iemand thuis is."]],
      ["public.power_factor", false, { sensitive: true }, ["Power factor", "Can show which kind of appliance is on."], ["Arbeidsfactor", "Kan tonen welk soort toestel aanstaat."]],
      ["public.peak_power", false, { sensitive: true }, ["Highest power", "Can show whether something was used recently."], ["Hoogste vermogen", "Kan tonen of er onlangs iets gebruikt is."]],
    ] },
    { id: "usage", shows: true, title: ["Usage", "Verbruik"], fields: [
      ["public.monthly_usage", true, {}, ["This month, and a chart per month", ""], ["Deze maand, en een grafiek per maand", ""]],
      ["public.usage_last_7_days", false, {}, ["Last 7 days", ""], ["Laatste 7 dagen", ""]],
      ["public.usage_last_month", false, {}, ["Last month", ""], ["Vorige maand", ""]],
      ["public.usage_year", false, {}, ["This year", ""], ["Dit jaar", ""]],
      ["public.usage_total", false, {}, ["Total since measuring began", ""], ["Totaal sinds het begin van de metingen", ""]],
      ["public.average_day", false, {}, ["Average per day", ""], ["Gemiddeld per dag", ""]],
      ["public.month_forecast", false, {}, ["Forecast for this month", ""], ["Verwachting voor deze maand", ""]],
      ["public.month_comparison", false, {}, ["Compared with last month, in %", ""], ["Vergeleken met vorige maand, in %", ""]],
      ["public.usage_today", false, { sensitive: true }, ["Today", "Can show whether someone is home right now."], ["Vandaag", "Kan tonen of er nu iemand thuis is."]],
      ["public.usage_yesterday", false, { sensitive: true }, ["Yesterday", "Can show on which days you were away."], ["Gisteren", "Kan tonen op welke dagen je weg was."]],
      ["public.highest_day", false, { sensitive: true }, ["Highest day, with its date", "Can show on which days you were away."], ["Hoogste dag, met datum", "Kan tonen op welke dagen je weg was."]],
      ["public.include_today", false, { sensitive: true }, ["Count today in the totals", "Live usage can be worked out from this."], ["Vandaag meetellen in de totalen", "Hieruit is het live verbruik af te leiden."]],
    ] },
    { id: "charts", shows: true, title: ["More charts", "Meer grafieken"], fields: [
      ["public.voltage_history", true, {}, ["Mains voltage", ""], ["Netspanning", ""]],
      ["public.frequency_history", false, {}, ["Mains frequency", ""], ["Netfrequentie", ""]],
      ["public.yearly_usage", false, {}, ["Usage per year", ""], ["Verbruik per jaar", ""]],
      ["public.daily_usage", false, { sensitive: true }, ["Usage per day", "Can show on which days you were away."], ["Verbruik per dag", "Kan tonen op welke dagen je weg was."]],
      ["public.hourly_usage", false, { sensitive: true }, ["Usage per hour", "Can show whether someone is home right now."], ["Verbruik per uur", "Kan tonen of er nu iemand thuis is."]],
      ["public.weekday_usage", false, { sensitive: true }, ["Average per weekday", "Can show on which weekdays you are usually away."], ["Gemiddeld per weekdag", "Kan tonen op welke weekdagen je meestal weg bent."]],
      ["public.power_history", false, { sensitive: true }, ["Power", "Can show whether someone is home right now."], ["Vermogen", "Kan tonen of er nu iemand thuis is."]],
      ["public.current_history", false, { sensitive: true }, ["Current", "Can show whether someone is home right now."], ["Stroom", "Kan tonen of er nu iemand thuis is."]],
    ] },
    { id: "costs", shows: true, title: ["Costs and CO₂", "Kosten en CO₂"], fields: [
      ["public.cost_month", false, {}, ["Costs this month", ""], ["Kosten deze maand", ""]],
      ["public.cost_year", false, {}, ["Costs this year", ""], ["Kosten dit jaar", ""]],
      ["public.cost_total", false, {}, ["Costs in total", ""], ["Kosten in totaal", ""]],
      ["public.cost_today", false, { sensitive: true }, ["Costs today", "Can show whether someone is home right now."], ["Kosten vandaag", "Kan tonen of er nu iemand thuis is."]],
      ["public.co2_month", false, {}, ["CO₂ this month", ""], ["CO₂ deze maand", ""]],
      ["public.co2_year", false, {}, ["CO₂ this year", ""], ["CO₂ dit jaar", ""]],
      ["energy.price_per_kwh", 0, { min: 0, max: 1000000, step: "any", neededBy: "public.cost_" },
        ["Price per kWh", "Look at your energy bill. Use the full price, including taxes."],
        ["Prijs per kWh", "Kijk op je energiefactuur. Neem de volledige prijs, met belastingen."]],
      ["energy.currency", "EUR", { required: true, pattern: "[A-Z]{3}" },
        ["Currency", "A code such as EUR, USD or GBP."], ["Munt", "Een code zoals EUR, USD of GBP."]],
      ["energy.co2_per_kwh", 0, { min: 0, max: 5000, step: "any", neededBy: "public.co2_" },
        ["Grams of CO₂ per kWh", "Depends on your country and supplier. You can look it up at Electricity Maps."],
        ["Gram CO₂ per kWh", "Hangt af van je land en leverancier. Je kunt het opzoeken bij Electricity Maps."]],
    ] },
    { id: "plug", shows: true, title: ["The plug itself", "De plug zelf"], fields: [
      ["public.uptime", false, {}, ["Time since the last restart", ""], ["Tijd sinds de laatste herstart", ""]],
      ["public.wifi_signal", false, {}, ["Wi-Fi signal strength", ""], ["Sterkte van het wifi-signaal", ""]],
      ["public.cloud_connected", false, {}, ["Connected to Shelly Cloud", ""], ["Verbonden met Shelly Cloud", ""]],
      ["public.free_memory", false, {}, ["Free memory", ""], ["Vrij geheugen", ""]],
      ["public.measuring_since", false, {}, ["Date when measuring began", ""], ["Datum waarop de metingen begonnen", ""]],
      ["public.meter_total", false, { sensitive: true }, ["Meter reading of the plug", "Live usage can be worked out from this."], ["Tellerstand van de plug", "Hieruit is het live verbruik af te leiden."]],
      ["public.firmware", false, { sensitive: true }, ["Firmware version", "Tells attackers which version you use."], ["Firmwareversie", "Vertelt aanvallers welke versie je gebruikt."]],
      ["public.update_available", false, { sensitive: true }, ["Available firmware update", "Tells attackers that your plug is not up to date."], ["Beschikbare firmware-update", "Vertelt aanvallers dat je plug niet bijgewerkt is."]],
    ] },
    { id: "link", advanced: true, title: ["Button to the private version", "Knop naar de privéversie"], fields: [
      ["private_link.enabled", true, {}, ["Show the button", ""], ["Toon de knop", ""]],
      ["private_link.url", "https://control.shelly.cloud", { type: "url", pattern: "https?://.+" },
        ["Address", ""], ["Adres", ""]],
      ["private_link.text", "", {},
        ["Text on the button", "Leave empty for “Private version”, translated for the visitor."],
        ["Tekst op de knop", "Laat leeg voor “Privéversie”, vertaald voor de bezoeker."]],
    ] },
    { id: "look", advanced: true, title: ["Appearance", "Uiterlijk"], fields: [
      ["appearance.theme", "auto", { choices: [["auto", "Same as the visitor's device", "Zoals het toestel van de bezoeker"],
        ["light", "Light", "Licht"], ["dark", "Dark", "Donker"]] }, ["Theme", ""], ["Thema", ""]],
      ["appearance.accent_color", "#257de0", { type: "color" }, ["Chart color", ""], ["Kleur van de grafieken", ""]],
      ["language_switch", true, {},
        ["Visitors can switch language", "Between English and Dutch."],
        ["Bezoekers kunnen van taal wisselen", "Tussen Engels en Nederlands."]],
    ] },
    { id: "history", advanced: true, title: ["Length of the charts", "Lengte van de grafieken"], fields: [
      ["history.months", 12, { min: 1, max: 120 }, ["Months", ""], ["Maanden", ""]],
      ["history.days", 30, { min: 1, max: 366 }, ["Days", ""], ["Dagen", ""]],
      ["history.hours", 48, { min: 1, max: 168 }, ["Hours of usage per hour", ""], ["Uren verbruik per uur", ""]],
      ["history.voltage_hours", 24, { min: 1, max: 168 },
        ["Hours in the voltage, frequency, power and current charts", "Older points are deleted."],
        ["Uren in de grafieken van spanning, frequentie, vermogen en stroom", "Oudere punten worden gewist."]],
    ] },
    { id: "technical", advanced: true, title: ["Technical", "Technisch"], fields: [
      ["server.port", 8080, { min: 1, max: 65535 },
        ["Port of the website", "Choose 1024 or higher on Linux."], ["Poort van de website", "Kies op Linux 1024 of hoger."]],
      ["server.address", "0.0.0.0", { required: true },
        ["Listen address", "0.0.0.0 is every network. Use 127.0.0.1 if only a proxy on the same computer needs access."],
        ["Luisteradres", "0.0.0.0 is elk netwerk. Kies 127.0.0.1 als alleen een proxy op dezelfde computer toegang nodig heeft."]],
      ["plug.poll_seconds", 10, { min: 2, max: 3600 },
        ["Read the plug every … seconds", ""], ["Lees de plug om de … seconden", ""]],
      ["storage.file", "data.json", { required: true },
        ["Data file", "Created automatically, next to config.yml."],
        ["Gegevensbestand", "Wordt automatisch aangemaakt, naast config.yml."]],
      ["storage.save_minutes", 5, { min: 1, max: 1440 },
        ["Save to disk every … minutes", ""], ["Bewaar op schijf om de … minuten", ""]],
      ["storage.retention_days", 0, { min: 0, max: 36500 },
        ["Keep usage for … days", "0 keeps everything. Ten years is about 100 kB."],
        ["Bewaar verbruik … dagen", "0 bewaart alles. Tien jaar is ongeveer 100 kB."]],
    ] },
  ].map((g) => ({ ...g, fields: g.fields.map(([name, value, options, en, nl]) =>
    ({ name, value, options, text: { en, nl } })) }));

  const fields = GROUPS.flatMap((g) => g.fields);
  const defaults = () => Object.fromEntries(fields.map((f) => [f.name, f.value]));
  const SECTIONS = ["", "plug", "server", "public", "energy", "private_link", "appearance", "history", "storage"];

  function toYaml(values, lang) {
    const out = [lang === "nl" ? "# Instellingen voor Shelly Plug Public Statistics" : "# Settings for Shelly Plug Public Statistics"];
    for (const section of SECTIONS) {
      out.push("");
      if (section) out.push(`${section}:`);
      for (const f of fields) {
        const dot = f.name.indexOf(".");
        if ((dot < 0 ? "" : f.name.slice(0, dot)) !== section) continue;
        const [label, help] = f.text[lang], indent = section ? "  " : "";
        out.push(`${indent}# ${label}${help ? `. ${help}` : ""}`);
        // JSON text, numbers and booleans are also valid YAML, with every special character escaped.
        out.push(`${indent}${f.name.slice(dot + 1)}: ${JSON.stringify(values[f.name])}`);
      }
    }
    return out.join("\n") + "\n";
  }

  const api = { GROUPS, fields, defaults, toYaml };
  if (typeof module !== "undefined") module.exports = api;
  else window.generator = api;
})();
