"""
Formula 1 Data Tool - Jolpica-F1 API Integration
Fetches historical race results, standings, and circuit data.
"""

from typing import Any, Dict
import httpx
from backend.app.services.jolpica_service import jolpica_service

# Base URL for the Jolpica-F1 API (modern Ergast-compatible endpoint)
JOLPICA_BASE_URL = "https://api.jolpi.ca/ergast/f1/"

# Default request timeout in seconds
REQUEST_TIMEOUT = 12.0


def get_race_results(
    year: int,
    round_number: int = None,
    race_name: str = None
) -> Dict[str, Any]:
    """
    Fetches race results for a specific Formula 1 season and round.

    Parameters:
        year (int): The championship season year (e.g., 2023, 2024; minimum 1950).
        round_number (int): The race round number of the season (e.g., 1 for season opener).

    Returns:
        dict: A structured dictionary containing race metadata and finishing order,
              or an error status with a helpful message.
    """
    # 1. Validate inputs
    if isinstance(year, bool) or not isinstance(year, int) or year < 1950:
        return {
            "status": "error",
            "message": "Invalid F1 season year."
        }

    if round_number is None and race_name:
        lookup = jolpica_service.find_round_by_name(
            race_name,
            year
        )

        if lookup.get("status") != "success":
            return lookup

        round_number = int(lookup["match"]["round"])

    if (
        isinstance(round_number, bool)
        or not isinstance(round_number, int)
        or round_number < 1
    ):
        return {
            "status": "error",
            "message": "Provide a valid round number or Grand Prix name."
        }

    # 2. Build the API URL
    url = f"{JOLPICA_BASE_URL}{year}/{round_number}/results.json"

    # 3. Perform the HTTP request with error handling
    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
            response = client.get(url)

        # Raise an exception if HTTP status code is 4xx or 5xx
        response.raise_for_status()
        data = response.json()

    except httpx.TimeoutException:
        return {
            "status": "error",
            "message": f"Request to Jolpica-F1 API timed out after {REQUEST_TIMEOUT} seconds. Please try again."
        }
    except httpx.HTTPStatusError as http_err:
        return {
            "status": "error",
            "message": f"Jolpica-F1 API returned HTTP status {http_err.response.status_code}."
        }
    except httpx.RequestError as req_err:
        return {
            "status": "error",
            "message": f"Network error while connecting to Jolpica-F1 API: {req_err}"
        }
    except Exception:
        return {
        "status": "error",
        "message": "An unexpected error occurred while fetching race results."
    }

    # 4. Parse the response structure
    try:
        race_table = data.get("MRData", {}).get("RaceTable", {})
        races = race_table.get("Races", [])

        # Check if race data exists for the requested season/round
        if not races:
            return {
                "status": "error",
                "message": f"No race results found for season {year}, round {round_number}."
            }

        race = races[0]
        results_list = race.get("Results", [])

        if not results_list:
            return {
                "status": "error",
                "message": f"Results list is empty for {race.get('raceName', 'the requested race')} ({year}, round {round_number})."
            }

        # 5. Extract finishing order and driver details
        extracted_results = []
        for entry in results_list:
            driver = entry.get("Driver", {})
            constructor = entry.get("Constructor", {})

            # Full name: Given Name + Family Name
            driver_name = f"{driver.get('givenName', '')} {driver.get('familyName', '')}".strip()
            team_name = constructor.get("name", "Unknown Team")

            extracted_results.append({
                "position": entry.get("position", "N/A"),
                "driver": driver_name or "Unknown Driver",
                "team": team_name,
                "points": entry.get("points", "0"),
                "status": entry.get("status", "Unknown")
            })

        # 6. Return structured dictionary
        return {
            "status": "success",
            "season": race.get("season", str(year)),
            "round": race.get("round", str(round_number)),
            "grand_prix": race.get("raceName", "Unknown Grand Prix"),
            "circuit": race.get("Circuit", {}).get("circuitName", "Unknown Circuit"),
            "date": race.get("date", "Unknown Date"),
            "total_entries": len(extracted_results),
            "results": extracted_results
        }

    except KeyError as key_err:
        return {
            "status": "error",
            "message": f"Unexpected data format received from Jolpica-F1 API (missing key: {key_err})."
        }
