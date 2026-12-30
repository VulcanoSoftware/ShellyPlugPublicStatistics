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
    { id: "public", title: ["What can everyone see?", "Wat mag iedereen zien?"], fields: [
      ["public.status", true, {}, ["Online or offline", ""], ["Online of offline", ""]],
      ["public.voltage", true, {}, ["Mains voltage", ""], ["Netspanning", ""]],
      ["public.frequency", true, {}, ["Mains frequency", ""], ["Netfrequentie", ""]],
      ["public.voltage_history", true, {}, ["Voltage chart", ""], ["Grafiek van de netspanning", ""]],
      ["public.monthly_usage", true, {}, ["Usage per month", ""], ["Verbruik per maand", ""]],
      ["public.daily_usage", false, { sensitive: true },
        ["Usage per day", "Can show on which days you were away."],
        ["Verbruik per dag", "Kan tonen op welke dagen je weg was."]],
      ["public.live_power", false, { sensitive: true },
        ["Live power", "Can show whether someone is home right now."],
        ["Live vermogen", "Kan tonen of er nu iemand thuis is."]],
      ["public.live_current", false, { sensitive: true },
        ["Live current", "Can show whether someone is home right now."],
        ["Live stroom", "Kan tonen of er nu iemand thuis is."]],
      ["public.include_today", false, { sensitive: true },
        ["Count today in the totals", "Live usage can be worked out from this."],
        ["Vandaag meetellen in de totalen", "Hieruit is het live verbruik af te leiden."]],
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
      ["history.voltage_hours", 24, { min: 1, max: 168 },
        ["Hours of voltage", "Older voltage data is deleted."],
        ["Uren netspanning", "Oudere spanningsgegevens worden gewist."]],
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
  const SECTIONS = ["", "plug", "server", "public", "private_link", "appearance", "history", "storage"];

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
