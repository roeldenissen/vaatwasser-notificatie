#!/usr/bin/env python3
"""
Vaatwasser Energieprijzen Notificatie

Dit script:
1. Haalt de day-ahead energieprijzen op via EnergyZero API
2. Vindt de goedkoopste 3 aaneengesloten uren tussen 22:00 en 07:00
3. Stuurt een push notificatie via NTFY.sh

Gebruik: python cheapest_hours.py
Vereist: NTFY_TOPIC environment variable
"""

import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# Configuratie
NIGHT_START_HOUR = 22  # Begin nachtperiode
NIGHT_END_HOUR = 7     # Einde nachtperiode
CONSECUTIVE_HOURS = 3  # Aantal aaneengesloten uren
TIMEZONE = ZoneInfo("Europe/Amsterdam")

# EnergyZero API configuratie
ENERGYZERO_API = "https://api.energyzero.nl/v1/energyprices"


def get_energy_prices() -> dict[datetime, float]:
    """
    Haal energieprijzen op voor vandaag en morgen via EnergyZero API.
    Returns een dict met datetime -> prijs (EUR/kWh incl. BTW)
    """
    now = datetime.now(TIMEZONE)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # We halen prijzen op voor vandaag en morgen
    from_date = today.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    till_date = (today + timedelta(days=2)).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    params = {
        "fromDate": from_date,
        "tillDate": till_date,
        "interval": 4,  # Per uur (4 = hourly in EnergyZero API)
        "usageType": 1,  # 1 = electricity
        "inclBtw": "true"  # Inclusief BTW
    }

    try:
        response = requests.get(ENERGYZERO_API, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as e:
        print(f"Fout bij ophalen prijzen: {e}")
        return {}

    prices = {}
    for item in data.get("Prices", []):
        # Parse de UTC timestamp en converteer naar lokale tijd
        utc_time = datetime.fromisoformat(item["readingDate"].replace("Z", "+00:00"))
        local_time = utc_time.astimezone(TIMEZONE)
        price = item["price"]
        prices[local_time] = price

    return prices


def get_night_hours(prices: dict[datetime, float]) -> dict[datetime, float]:
    """
    Filter prijzen voor alleen de nachtelijke uren (22:00 - 07:00).
    """
    today = datetime.now(TIMEZONE).date()
    tomorrow = today + timedelta(days=1)

    night_prices = {}

    for dt, price in prices.items():
        # Vandaag 22:00-23:59
        if dt.date() == today and dt.hour >= NIGHT_START_HOUR:
            night_prices[dt] = price
        # Morgen 00:00-06:59
        elif dt.date() == tomorrow and dt.hour < NIGHT_END_HOUR:
            night_prices[dt] = price

    return night_prices


def find_cheapest_window(
    prices: dict[datetime, float],
    window_size: int = CONSECUTIVE_HOURS
) -> tuple[datetime, float, list[float]]:
    """
    Vind het goedkoopste aaneengesloten blok van `window_size` uren.

    Returns:
        - start_time: starttijd van het goedkoopste blok
        - avg_price: gemiddelde prijs per kWh
        - hourly_prices: lijst van uurprijzen in het blok
    """
    # Sorteer op tijd
    sorted_prices = sorted(prices.items(), key=lambda x: x[0])

    if len(sorted_prices) < window_size:
        raise ValueError(f"Niet genoeg prijsdata: {len(sorted_prices)} uren beschikbaar, {window_size} nodig")

    best_start = None
    best_avg = float('inf')
    best_prices = []

    for i in range(len(sorted_prices) - window_size + 1):
        window = sorted_prices[i:i + window_size]

        # Controleer of de uren aaneengesloten zijn
        is_consecutive = True
        for j in range(1, len(window)):
            expected_time = window[j-1][0] + timedelta(hours=1)
            if window[j][0] != expected_time:
                is_consecutive = False
                break

        if not is_consecutive:
            continue

        window_prices = [p[1] for p in window]
        avg_price = sum(window_prices) / len(window_prices)

        if avg_price < best_avg:
            best_avg = avg_price
            best_start = window[0][0]
            best_prices = window_prices

    if best_start is None:
        raise ValueError("Geen aaneengesloten blok van uren gevonden")

    return best_start, best_avg, best_prices


def find_most_expensive_window(
    prices: dict[datetime, float],
    window_size: int = CONSECUTIVE_HOURS
) -> tuple[datetime, float]:
    """
    Vind het duurste aaneengesloten blok (voor vergelijking).
    """
    sorted_prices = sorted(prices.items(), key=lambda x: x[0])

    worst_start = None
    worst_avg = float('-inf')

    for i in range(len(sorted_prices) - window_size + 1):
        window = sorted_prices[i:i + window_size]

        # Controleer of de uren aaneengesloten zijn
        is_consecutive = True
        for j in range(1, len(window)):
            expected_time = window[j-1][0] + timedelta(hours=1)
            if window[j][0] != expected_time:
                is_consecutive = False
                break

        if not is_consecutive:
            continue

        window_prices = [p[1] for p in window]
        avg_price = sum(window_prices) / len(window_prices)

        if avg_price > worst_avg:
            worst_avg = avg_price
            worst_start = window[0][0]

    return worst_start, worst_avg


def send_notification(
    start_time: datetime,
    end_time: datetime,
    avg_price: float,
    hourly_prices: list[float],
    expensive_avg: float
) -> bool:
    """
    Stuur push notificatie via NTFY.sh
    """
    ntfy_topic = os.environ.get("NTFY_TOPIC")

    if not ntfy_topic:
        print("FOUT: NTFY_TOPIC environment variable niet ingesteld")
        return False

    # Bereken besparing (aanname: 1.5 kWh per vaatwasbeurt)
    kwh_usage = 1.5
    savings = (expensive_avg - avg_price) * kwh_usage

    # Format prijzen per uur
    price_breakdown = "\n".join([
        f"  {(start_time + timedelta(hours=i)).strftime('%H:%M')}: EUR {price:.4f}/kWh"
        for i, price in enumerate(hourly_prices)
    ])

    message = f"""Goedkoopste 3 uur vannacht:
{start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}

Gem. prijs: EUR {avg_price:.4f}/kWh
Besparing: EUR {savings:.2f} vs duurste uren

Prijzen per uur:
{price_breakdown}

Stel je vaatwasser in op {start_time.strftime('%H:%M')}!"""

    title = f"Vaatwasser: start om {start_time.strftime('%H:%M')}"

    try:
        response = requests.post(
            f"https://ntfy.sh/{ntfy_topic}",
            data=message.encode('utf-8'),
            headers={
                "Title": title,
                "Priority": "default",
                "Tags": "dish,euro,clock"
            }
        )
        response.raise_for_status()
        print(f"Notificatie verzonden naar topic: {ntfy_topic}")
        return True
    except requests.RequestException as e:
        print(f"Fout bij verzenden notificatie: {e}")
        return False


def main():
    """Hoofdfunctie"""
    now = datetime.now(TIMEZONE)
    print(f"Start: {now.strftime('%Y-%m-%d %H:%M:%S')}")

    # Check of het lokaal 19:00 is (workflow draait op twee UTC-tijden voor zomer/wintertijd)
    if os.environ.get("GITHUB_ACTIONS") and now.hour != 19:
        print(f"Overgeslagen: lokale tijd is {now.hour}:00, niet 19:00")
        sys.exit(0)

    print("-" * 50)

    # 1. Haal prijzen op
    print("Prijzen ophalen van EnergyZero...")
    all_prices = get_energy_prices()

    if not all_prices:
        print("FOUT: Geen prijzen ontvangen")
        sys.exit(1)

    print(f"Totaal {len(all_prices)} uurprijzen opgehaald")

    # 2. Filter nachtelijke uren
    night_prices = get_night_hours(all_prices)
    print(f"Totaal {len(night_prices)} nachtelijke uren gefilterd (22:00-07:00)")

    if len(night_prices) < CONSECUTIVE_HOURS:
        print(f"FOUT: Niet genoeg nachtelijke prijzen beschikbaar ({len(night_prices)} < {CONSECUTIVE_HOURS})")
        print("Tip: Prijzen voor morgen zijn meestal pas na 14:30 beschikbaar")
        sys.exit(1)

    # 3. Vind goedkoopste en duurste blok
    try:
        start_time, avg_price, hourly_prices = find_cheapest_window(night_prices)
        end_time = start_time + timedelta(hours=CONSECUTIVE_HOURS)
        _, expensive_avg = find_most_expensive_window(night_prices)
    except ValueError as e:
        print(f"FOUT: {e}")
        sys.exit(1)

    print(f"\nGoedkoopste {CONSECUTIVE_HOURS} uur gevonden:")
    print(f"  Tijd: {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}")
    print(f"  Gem. prijs: EUR {avg_price:.4f}/kWh")
    print(f"  Duurste gem.: EUR {expensive_avg:.4f}/kWh")

    # 4. Stuur notificatie
    print("\nNotificatie versturen...")
    success = send_notification(start_time, end_time, avg_price, hourly_prices, expensive_avg)

    if success:
        print("Klaar!")
    else:
        print("Notificatie versturen mislukt")
        sys.exit(1)


if __name__ == "__main__":
    main()
