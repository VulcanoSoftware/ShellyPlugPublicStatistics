# Shelly Plug Public Statistics

*[English](README.md)*

Een kleine openbare webpagina voor je **Shelly Plug PM Gen3**. Bezoekers zien wat jij wilt delen, zoals het
verbruik per maand en de netspanning. Alles wat privé is, blijft op [control.shelly.cloud](https://control.shelly.cloud).

**[Maak je config.yml en volg de stappen](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/)** ·
**[Bekijk een demo](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/demo/)**

- **Licht:** één Python-bestand en ongeveer 23 MB geheugen. Je hebt Python 3.9 of nieuwer nodig. Alleen Windows heeft ook `tzdata` nodig.
- **Eén instellingenbestand:** alles staat in `config.yml`.
- **Standaard privé:** opties die kunnen tonen of je thuis bent, staan uit. Een veld dat uit staat, verlaat de server nooit.
- **Engels en Nederlands**, voor jou en voor je bezoekers.

## Snel starten

1. Maak `config.yml` met de [config-generator](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/).
2. Download [shelly_stats.py](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/shelly_stats.py) naar dezelfde map.
3. Controleer je instellingen en start:

```bash
python3 shelly_stats.py --check
python3 shelly_stats.py
```

De generator legt ook uit hoe je het automatisch laat starten en veilig online zet.
Zet de plug zelf nooit open naar het internet.

## Wat kun je tonen?

Je kiest elk onderdeel zelf. Opties met ⚠️ kunnen iets verraden over je thuis of je beveiliging. Ze staan standaard uit.

| Groep | Opties |
|---|---|
| Nu | online/offline, netspanning, netfrequentie, laagste en hoogste spanning, laatste meting, vermogen ⚠️, stroom ⚠️, schijnbaar vermogen ⚠️, arbeidsfactor ⚠️, hoogste vermogen ⚠️ |
| Verbruik | deze maand, laatste 7 dagen, vorige maand, dit jaar, totaal, gemiddeld per dag, verwachting voor deze maand, vergelijking met vorige maand, vandaag ⚠️, gisteren ⚠️, hoogste dag ⚠️ |
| Kosten en CO₂ | kosten per maand, per jaar en in totaal, CO₂ per maand en jaar, kosten vandaag ⚠️ |
| Grafieken | verbruik per maand en jaar, netspanning, netfrequentie, verbruik per dag ⚠️, uur ⚠️ en weekdag ⚠️, vermogen ⚠️, stroom ⚠️ |
| De plug | tijd sinds herstart, wifi-signaal, verbinding met Shelly Cloud, vrij geheugen, begin van de metingen, tellerstand ⚠️, firmware ⚠️, firmware-update ⚠️ |

Een update maakt nooit vanzelf meer openbaar: nieuwe opties blijven uit tot je ze aanzet.

## Wat wordt opgeslagen?

Het programma maakt `data.json` aan, naast `config.yml`. Daarin staat:

| Gegeven | Hoelang |
|---|---|
| Verbruik per dag | altijd, of `storage.retention_days` |
| Verbruik per uur, alleen als je het toont | `history.hours`, standaard 48 uur |
| Gemiddelde, laagste en hoogste waarde per 10 minuten, voor de grafieken die je toont | `history.voltage_hours`, standaard 24 uur |
| Laatste tellerstand, totaal verbruik en eerste dag | alleen de nieuwste |

Geschiedenis die je niet toont, wordt ook niet opgeslagen. Standaard geldt dat onder meer voor vermogen en stroom. Bezoekers worden niet gelogd en er zijn geen cookies.
De taal die een bezoeker kiest, wordt in zijn eigen browser onthouden.

Het maandtotaal wordt standaard één keer per dag bijgewerkt. Wie het elke dag noteert, kan wel het verbruik per dag berekenen.

Meewerken? Zie [Development](README.md#development) (Engels).

Dit is een onafhankelijk project, niet gemaakt door of verbonden met Shelly.
