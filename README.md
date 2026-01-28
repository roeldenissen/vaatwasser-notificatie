# Vaatwasser Energieprijzen Notificatie

Ontvang elke dag om 19:00 een push notificatie met de goedkoopste 3 aaneengesloten uren om je vaatwasser te draaien vannacht (22:00 - 07:00).

Perfect voor mensen met een **dynamisch energiecontract** (Coolblue Energie, ANWB Energie, Tibber, etc.).

## Hoe het werkt

1. Elke dag om 19:00 haalt een GitHub Actions workflow de energieprijzen op
2. Het script berekent het goedkoopste 3-uurs blok tussen 22:00 en 07:00
3. Je ontvangt een push notificatie via NTFY met de optimale starttijd

## Voorbeeld notificatie

```
Vaatwasser: start om 02:00

Goedkoopste 3 uur vannacht:
02:00 - 05:00

Gem. prijs: EUR 0.0823/kWh
Besparing: EUR 0.12 vs duurste uren

Prijzen per uur:
  02:00: EUR 0.0756/kWh
  03:00: EUR 0.0834/kWh
  04:00: EUR 0.0879/kWh

Stel je vaatwasser in op 02:00!
```

## Setup (5 minuten)

### Stap 1: Fork deze repository

Klik op de **Fork** knop rechtsboven op deze pagina om een kopie te maken naar je eigen GitHub account.

### Stap 2: Installeer de NTFY app

Download de NTFY app op je telefoon:
- **iOS**: [App Store](https://apps.apple.com/app/ntfy/id1625396347)
- **Android**: [Google Play](https://play.google.com/store/apps/details?id=io.heckel.ntfy)

### Stap 3: Kies een unieke topic naam

Bedenk een unieke topic naam, bijvoorbeeld:
- `mijn-vaatwasser-abc123`
- `energie-alert-roel`
- `dishwasher-[jouw-naam]`

> ⚠️ **Belangrijk**: Kies iets unieks! Iedereen die je topic naam kent kan je notificaties zien.

### Stap 4: Subscribe op je topic in de app

1. Open de NTFY app
2. Tik op **+** of **Subscribe**
3. Vul je gekozen topic naam in
4. Tik op **Subscribe**

### Stap 5: Voeg de secret toe aan GitHub

1. Ga naar je geforkte repository op GitHub
2. Ga naar **Settings** → **Secrets and variables** → **Actions**
3. Klik op **New repository secret**
4. Naam: `NTFY_TOPIC`
5. Waarde: je gekozen topic naam (bijv. `mijn-vaatwasser-abc123`)
6. Klik op **Add secret**

### Stap 6: Test de workflow

1. Ga naar **Actions** in je repository
2. Klik op **Vaatwasser Notificatie** in de linker sidebar
3. Klik op **Run workflow** → **Run workflow**
4. Wacht ~30 seconden
5. Je zou nu een notificatie moeten ontvangen!

## Veelgestelde vragen

### Werkt dit met mijn energieleverancier?

Ja! Dit script gebruikt de EPEX day-ahead marktprijzen via de EnergyZero API. Deze prijzen worden gebruikt door:
- Coolblue Energie
- ANWB Energie
- Tibber
- Vandebron
- EasyEnergy
- En vele anderen...

De kale marktprijzen zijn voor iedereen gelijk. Alleen de opslag/toeslagen verschillen per leverancier.

### Wanneer worden de prijzen bekend?

De prijzen voor de volgende dag zijn beschikbaar vanaf ~14:30. Daarom draait dit script om 19:00 - dan zijn de prijzen zeker beschikbaar.

### Kan ik de tijden aanpassen?

Ja! In `cheapest_hours.py` kun je aanpassen:
- `NIGHT_START_HOUR = 22` - Begintijd nachtperiode
- `NIGHT_END_HOUR = 7` - Eindtijd nachtperiode
- `CONSECUTIVE_HOURS = 3` - Aantal aaneengesloten uren

### Kan ik de notificatietijd aanpassen?

Ja! In `.github/workflows/notify.yml` kun je de cron aanpassen:
```yaml
schedule:
  - cron: '0 18 * * *'  # 18:00 UTC = 19:00 CET
```

Gebruik een [cron calculator](https://crontab.guru/) om de juiste tijd te bepalen.

### Kost dit geld?

Nee! Alles is gratis:
- GitHub Actions is gratis voor publieke repositories
- NTFY.sh is gratis
- EnergyZero API is gratis

## Lokaal testen

```bash
# Installeer dependencies
pip install -r requirements.txt

# Stel je topic in
export NTFY_TOPIC="mijn-test-topic"

# Draai het script
python cheapest_hours.py
```

## Licentie

MIT License - Gebruik het zoals je wilt!

## Credits

- Energieprijzen via [EnergyZero](https://www.energyzero.nl/) API
- Push notificaties via [NTFY.sh](https://ntfy.sh/)
- Gehost op [GitHub Actions](https://github.com/features/actions)
