"use strict";
const { GROUPS, fields, defaults, toYaml } = window.generator;
const preview = document.querySelector('meta[name="preview"]')?.content;
// The program is part of this website, so a pull request preview offers its own version.
const PROGRAM = new URL("shelly_stats.py", location.href).href;
const $ = (id) => document.getElementById(id);

const TEXT = {
  en: {
    intro: "Show the statistics of your Shelly Plug PM Gen3 on a public web page, without giving away anything private. Fill in your settings here and follow the steps.",
    demo: "See a demo", source: "Source code", step1: "Choose your settings", step2: "Download config.yml",
    step3: "Install and start", step4: "Put it online", help: "Questions", copy: "Copy", copied: "Copied",
    download: "Download config.yml",
    local: "Everything on this page stays in your browser. Your settings and password are not sent anywhere.",
    problem: "Check these settings first: ", visible: "What can everyone see?",
    presets: { basic: "Only the basics", safe: "Everything that is not sensitive", all: "Everything" },
    legend: "Orange options can reveal something about your home or your security.",
    count: (n, all) => `${n} of ${all} on`, 
    needs: "You need a computer that is always on, in the same network as the plug, with Python 3.9 or newer. The program is one small file.",
    online1: "The page now works inside your own network. To let everyone see it, use one of these. Both also give you HTTPS.",
    online2: "Cloudflare Tunnel: nothing has to be opened in your router. Point the tunnel to port {port}.",
    online3: "A reverse proxy such as Caddy, if you already have one. Send your domain to port {port}.",
    online4: "Never open the plug itself to the internet. Only open this page.",
    preview: (p) => `Test version of ${p}. The program you download here is also the test version.`,
  },
  nl: {
    intro: "Toon de statistieken van je Shelly Plug PM Gen3 op een openbare webpagina, zonder iets privés prijs te geven. Vul hier je instellingen in en volg de stappen.",
    demo: "Bekijk een demo", source: "Broncode", step1: "Kies je instellingen", step2: "Download config.yml",
    step3: "Installeren en starten", step4: "Online zetten", help: "Vragen", copy: "Kopieer", copied: "Gekopieerd",
    download: "Download config.yml",
    local: "Alles op deze pagina blijft in je browser. Je instellingen en wachtwoord worden nergens naartoe gestuurd.",
    problem: "Controleer eerst deze instellingen: ", visible: "Wat mag iedereen zien?",
    presets: { basic: "Alleen de basis", safe: "Alles wat niet gevoelig is", all: "Alles" },
    legend: "Oranje opties kunnen iets verraden over je thuis of je beveiliging.",
    count: (n, all) => `${n} van ${all} aan`, 
    needs: "Je hebt een computer nodig die altijd aanstaat, in hetzelfde netwerk als de plug, met Python 3.9 of nieuwer. Het programma is één klein bestand.",
    online1: "De pagina werkt nu binnen je eigen netwerk. Wil je dat iedereen ze kan zien, kies dan een van deze manieren. Beide geven je ook HTTPS.",
    online2: "Cloudflare Tunnel: je hoeft niets open te zetten in je router. Laat de tunnel naar poort {port} wijzen.",
    online3: "Een reverse proxy zoals Caddy, als je er al een hebt. Stuur je domein door naar poort {port}.",
    online4: "Zet de plug zelf nooit open naar het internet. Zet alleen deze pagina open.",
    preview: (p) => `Testversie van ${p}. Het programma dat je hier downloadt, is ook de testversie.`,
  },
};

const LINUX = {
  setup: () => `sudo useradd --system --create-home --home-dir /opt/shelly-stats --shell /usr/sbin/nologin shelly-stats
sudo curl -fL -o /opt/shelly-stats/shelly_stats.py "${PROGRAM}"
sudo nano /opt/shelly-stats/config.yml`,
  check: () => `sudo chown -R shelly-stats: /opt/shelly-stats
sudo chmod 600 /opt/shelly-stats/config.yml
sudo -u shelly-stats python3 /opt/shelly-stats/shelly_stats.py --config /opt/shelly-stats/config.yml --check`,
  service: () => `sudo tee /etc/systemd/system/shelly-stats.service > /dev/null <<'EOF'
[Unit]
Description=Shelly Plug Public Statistics
Wants=network-online.target
After=network-online.target

[Service]
User=shelly-stats
ExecStart=/usr/bin/python3 /opt/shelly-stats/shelly_stats.py --config /opt/shelly-stats/config.yml
Restart=on-failure
RestartSec=10
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/opt/shelly-stats

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now shelly-stats`,
};

// Each step: [English, Dutch, command]
const INSTALL = {
  linux: () => [
    ["Create a folder with its own user, and download the program. The last line opens an editor: paste your config.yml there, then press Ctrl+O, Enter and Ctrl+X.",
      "Maak een map met een eigen gebruiker en download het programma. De laatste regel opent een editor: plak daar je config.yml en druk op Ctrl+O, Enter en Ctrl+X.", LINUX.setup()],
    ["Check your settings and the connection with the plug.", "Controleer je instellingen en de verbinding met de plug.", LINUX.check()],
    ["Start it, now and after every reboot.", "Start het, nu en na elke herstart.", LINUX.service()],
    ["Open this address on another device in your network. Replace SERVER-IP with the IP address of this computer.",
      "Open dit adres op een ander toestel in je netwerk. Vervang SERVER-IP door het IP-adres van deze computer.", address("SERVER-IP")],
  ],
  windows: () => [
    ["Install Python from python.org. Then open PowerShell and add the list of time zones, which Windows does not have.",
      "Installeer Python via python.org. Open daarna PowerShell en voeg de lijst met tijdzones toe, want die heeft Windows niet.", "py -m pip install tzdata"],
    ["Make a folder in PowerShell and download the program. Then put your config.yml in the folder that opens.",
      "Maak een map in PowerShell en download het programma. Zet daarna je config.yml in de map die opengaat.",
      `mkdir "$HOME\\shelly-stats"
cd "$HOME\\shelly-stats"
Invoke-WebRequest "${PROGRAM}" -OutFile shelly_stats.py
explorer .`],
    ["Check your settings and the connection with the plug.", "Controleer je instellingen en de verbinding met de plug.", "py shelly_stats.py --check"],
    ["Start it. It runs as long as this window is open; Ctrl+C stops it.", "Start het. Het draait zolang dit venster openstaat; Ctrl+C stopt het.", "py shelly_stats.py"],
    ["Open this address on the same computer.", "Open dit adres op dezelfde computer.", address("localhost")],
  ],
  mac: () => [
    ["Install Python from python.org.", "Installeer Python via python.org."],
    ["Make a folder in Terminal and download the program. Then put your config.yml in the folder that opens.",
      "Maak een map in Terminal en download het programma. Zet daarna je config.yml in de map die opengaat.",
      `mkdir -p ~/shelly-stats && cd ~/shelly-stats
curl -fL -o shelly_stats.py "${PROGRAM}"
open .`],
    ["Check your settings and the connection with the plug.", "Controleer je instellingen en de verbinding met de plug.", "python3 shelly_stats.py --check"],
    ["Start it. It runs as long as this window is open; Ctrl+C stops it.", "Start het. Het draait zolang dit venster openstaat; Ctrl+C stopt het.", "python3 shelly_stats.py"],
    ["Open this address on the same computer.", "Open dit adres op dezelfde computer.", address("localhost")],
  ],
};

// Each question: [English question, English answer, Dutch question, Dutch answer, command]
const FAQ = () => [
  ["The check cannot reach the plug. What now?",
    "Check the IP address in the Shelly app, and that this computer is in the same network. Give the plug a fixed IP address in your router, so the address does not change later.",
    "De controle kan de plug niet bereiken. Wat nu?",
    "Controleer het IP-adres in de Shelly-app en of deze computer in hetzelfde netwerk zit. Geef de plug een vast IP-adres in je router, zodat het adres later niet verandert."],
  ["Why is there no usage yet?",
    "Counting starts when you first start the program. Today is not shown by default, so the first number appears tomorrow. Older data from the Shelly app is not included.",
    "Waarom zie ik nog geen verbruik?",
    "Het tellen begint bij de eerste start. Vandaag wordt standaard niet getoond, dus het eerste cijfer verschijnt morgen. Oudere gegevens uit de Shelly-app komen niet mee."],
  ["How do I change a setting later?", "Edit config.yml and restart the program. On Linux:",
    "Hoe wijzig ik later een instelling?", "Pas config.yml aan en start het programma opnieuw. Op Linux:",
    "sudo nano /opt/shelly-stats/config.yml\nsudo systemctl restart shelly-stats"],
  ["How do I update?", "Download the program again and restart it. Your settings and data stay. On Linux:",
    "Hoe werk ik het bij?", "Download het programma opnieuw en start het opnieuw. Je instellingen en gegevens blijven staan. Op Linux:",
    `sudo curl -fL -o /opt/shelly-stats/shelly_stats.py "${PROGRAM}"\nsudo systemctl restart shelly-stats`],
  ["Something goes wrong. Where do I look?", "The program prints its messages in the window. On Linux you find them here:",
    "Er gaat iets mis. Waar kijk ik?", "Het programma toont zijn meldingen in het venster. Op Linux vind je ze hier:",
    "sudo journalctl -u shelly-stats -n 50"],
  ["What do I need to back up?",
    "Two files: config.yml and data.json. Keep config.yml private if it contains a password.",
    "Waarvan maak ik een back-up?",
    "Twee bestanden: config.yml en data.json. Houd config.yml privé als er een wachtwoord in staat."],
];

const saved = {
  get() { try { return localStorage.getItem("language"); } catch { return null; } },
  set(v) { try { localStorage.setItem("language", v); } catch { /* private mode */ } },
};
const values = defaults();
let lang = TEXT[saved.get()] ? saved.get() : "en";
let os = /Windows/.test(navigator.userAgent) ? "windows" : /Mac OS X/.test(navigator.userAgent) && !/iPhone|iPad/.test(navigator.userAgent) ? "mac" : "linux";

function address(host) { return `http://${host}:${values["server.port"]}`; }

function el(tag, props = {}, ...children) {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...children);
  return n;
}
function command(text) {
  const copy = el("button", { type: "button", className: "copy", textContent: TEXT[lang].copy });
  copy.addEventListener("click", () => copyText(text, copy));
  return el("div", { className: "command" }, el("pre", { textContent: text, tabIndex: 0 }), copy);
}
async function copyText(text, button) {
  try {
    await navigator.clipboard.writeText(text);
  } catch { // no clipboard permission
    const area = el("textarea", { value: text });
    document.body.append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
  button.textContent = TEXT[lang].copied;
  setTimeout(() => { button.textContent = TEXT[lang].copy; }, 1500);
}

function fieldRow(f) {
  const [label, help] = f.text[lang], o = f.options, id = `f-${f.name}`;
  let input;
  if (o.choices) {
    input = el("select", { id }, ...o.choices.map(([value, en, nl]) => el("option", { value, textContent: lang === "nl" ? nl : en })));
  } else {
    const type = typeof f.value === "boolean" ? "checkbox" : typeof f.value === "number" ? "number" : o.type || "text";
    input = el("input", { id, type, required: !!o.required || type === "number", placeholder: o.placeholder || "", autocomplete: type === "password" ? "new-password" : "off", spellcheck: false });
    for (const k of ["min", "max", "step", "pattern"]) if (o[k] != null) input[k] = o[k];
    if (o.list) input.setAttribute("list", o.list);
  }
  const check = input.type === "checkbox";
  if (check) input.checked = values[f.name]; else input.value = values[f.name];
  input.addEventListener("input", () => {
    values[f.name] = check ? input.checked : typeof f.value === "number" ? input.valueAsNumber : input.value;
    update();
  });
  // Show a mistake after leaving the field, not while typing.
  input.addEventListener("change", () => row.classList.toggle("wrong", !input.checkValidity()));
  const row = el("div", { className: `field${check ? " check" : ""}${o.sensitive ? " sensitive" : ""}` });
  const name = el("label", { htmlFor: id, textContent: label });
  row.append(...(check ? [input, name] : [name, input]));
  if (help) {
    row.append(el("small", { id: `${id}-help`, textContent: help }));
    input.setAttribute("aria-describedby", `${id}-help`);
  }
  return row;
}

function buildForm() {
  const first = !$("form").children.length;
  const open = new Set([...document.querySelectorAll("#form details[open]")].map((d) => d.id));
  if (first) open.add("g-live");
  const title = (g) => g.title[lang === "nl" ? 1 : 0];
  const t = TEXT[lang];
  const presets = el("div", { className: "visible" }, el("h3", { textContent: t.visible }),
    el("div", { className: "presets" }, ...Object.entries(t.presets).map(([name, label]) => {
      const button = el("button", { type: "button", textContent: label });
      button.addEventListener("click", () => {
        for (const f of fields.filter((x) => x.name.startsWith("public.")))
          values[f.name] = name === "all" || (name === "safe" && !f.options.sensitive) || (name === "basic" && f.value);
        buildForm();
        update();
      });
      return button;
    })), el("small", { textContent: t.legend }));
  $("form").replaceChildren(...GROUPS.flatMap((g) => {
    if (!g.advanced && !g.shows) return el("fieldset", {}, el("legend", { textContent: title(g) }), ...g.fields.map(fieldRow));
    const group = el("details", { id: `g-${g.id}`, className: "group", open: open.has(`g-${g.id}`) },
      el("summary", {}, `${title(g)} `, el("small", { className: "count" })), ...g.fields.map(fieldRow));
    return g.id === "live" ? [presets, group] : group;
  }));
}

function mistakes() {
  return fields.filter((f) => {
    const input = $(`f-${f.name}`);
    if (f.name.startsWith("private_link.") && !values["private_link.enabled"]) return false;
    if (f.name === "private_link.url" && !input.value) return true;
    if (f.name === "timezone") {
      try { new Intl.DateTimeFormat("en", { timeZone: input.value }); } catch { return true; }
    }
    const { neededBy } = f.options;
    if (neededBy && !(values[f.name] > 0) && fields.some((x) => x.name.startsWith(neededBy) && values[x.name])) return true;
    return !input.checkValidity() || (input.required && !input.value.trim());
  });
}

function update() {
  const t = TEXT[lang], wrong = mistakes(), port = values["server.port"];
  for (const g of GROUPS.filter((x) => x.shows)) {
    const options = g.fields.filter((f) => f.name.startsWith("public."));
    document.querySelector(`#g-${g.id} .count`).textContent = t.count(options.filter((f) => values[f.name]).length, options.length);
  }
  $("yaml").textContent = toYaml(values, lang);
  $("download").disabled = wrong.length > 0;
  $("problem").hidden = !wrong.length;
  $("problem").textContent = t.problem + wrong.map((f) => f.text[lang][0]).join(", ");
  for (const key of ["online2", "online3"])
    document.querySelector(`[data-t="${key}"]`).textContent = t[key].replace("{port}", port);
  $("install").replaceChildren(...INSTALL[os]().map(([en, nl, cmd]) => {
    const li = el("li", {}, lang === "nl" ? nl : en);
    if (cmd) li.append(command(cmd));
    return li;
  }));
}

function render() {
  const t = TEXT[lang];
  document.documentElement.lang = lang;
  $("language").value = lang;
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = t[n.dataset.t]; });
  document.querySelector('[data-copy="yaml"]').textContent = t.copy;
  if (preview) {
    $("preview").hidden = false;
    $("preview").textContent = t.preview(preview);
  }
  $("faq").replaceChildren(...FAQ().map(([qe, ae, qn, an, cmd]) => {
    const d = el("details", {}, el("summary", { textContent: lang === "nl" ? qn : qe }), el("p", { textContent: lang === "nl" ? an : ae }));
    if (cmd) d.append(command(cmd));
    return d;
  }));
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.os === os));
  buildForm();
  update();
}

try { $("timezones").append(...Intl.supportedValuesOf("timeZone").map((z) => el("option", { value: z }))); } catch { /* old browser */ }
values.timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || values.timezone;
values.language = lang;
$("form").addEventListener("submit", (e) => e.preventDefault());
$("language").addEventListener("change", (e) => {
  // The page language follows along, unless a different one was chosen in the form.
  if (values.language === lang) values.language = e.target.value;
  lang = e.target.value;
  saved.set(lang);
  render();
});
$("tabs").addEventListener("click", (e) => {
  if (!e.target.dataset.os) return;
  os = e.target.dataset.os;
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.os === os));
  update();
});
document.querySelector('[data-copy="yaml"]').addEventListener("click", (e) => copyText($("yaml").textContent, e.target));
$("download").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([$("yaml").textContent], { type: "application/yaml" }));
  el("a", { href: url, download: "config.yml" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
render();
