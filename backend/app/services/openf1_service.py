
"""
OpenF1 service - retrieves the latest recorded F1 session and positions.
"""

from datetime import datetime, timezone
from typing import Any, Dict
import requests

BASE_URL = "https://api.openf1.org/v1"
TIMEOUT = 15


def get_latest_session_data() -> Dict[str, Any]:
    """Fetch the latest recorded session and each driver's latest position."""

    try:
        session_response = requests.get(
            f"{BASE_URL}/sessions",
            params={"session_key": "latest"},
            timeout=TIMEOUT,
        )
        session_response.raise_for_status()
        sessions = session_response.json()

        if not sessions:
            return {"status": "error", "message": "No F1 session data is available."}

        session = sessions[-1]
        session_key = session["session_key"]

        position_response = requests.get(
            f"{BASE_URL}/position",
            params={"session_key": session_key},
            timeout=TIMEOUT,
        )
        position_response.raise_for_status()
        positions = position_response.json()

        driver_response = requests.get(
            f"{BASE_URL}/drivers",
            params={"session_key": session_key},
            timeout=TIMEOUT,
        )
        driver_response.raise_for_status()
        drivers = driver_response.json()

        # Keep the newest recorded position for each driver.
        latest_positions = {}
        for item in positions:
            number = item.get("driver_number")
            if number is None:
                continue

            previous = latest_positions.get(number)
            if previous is None or item.get("date", "") > previous.get("date", ""):
                latest_positions[number] = item

        driver_details = {
            driver.get("driver_number"): driver
            for driver in drivers
        }

        results = []
        for number, position in latest_positions.items():
            driver = driver_details.get(number, {})
            results.append({
                "position": position.get("position"),
                "driver": (
                    driver.get("full_name")
                    or driver.get("broadcast_name")
                    or f"Driver {number}"
                ),
                "team": driver.get("team_name", "Unknown"),
                "driver_number": number,
                "recorded_at": position.get("date"),
            })

        results.sort(key=lambda item: (
            item["position"] is None,
            item["position"] if item["position"] is not None else 999
        ))

        now = datetime.now(timezone.utc)
        session_end = datetime.fromisoformat(
            session["date_end"].replace("Z", "+00:00")
        )
        session_start = datetime.fromisoformat(
            session["date_start"].replace("Z", "+00:00")
        )
        is_active = session_start <= now < session_end

        return {
            "status": "success",
            "data_type": (
                "live_session_data" if is_active
                else "latest_recorded_session_data"
            ),
            "session_status": "active" if is_active else "completed",
            "session_name": session.get("session_name"),
            "session_type": session.get("session_type"),
            "circuit": session.get("circuit_short_name"),
            "location": session.get("location"),
            "country": session.get("country_name"),
            "date_start": session.get("date_start"),
            "date_end": session.get("date_end"),
            "session_key": session_key,
            "position_records_found": len(positions),
            "drivers": results,
        }

    except requests.RequestException as exc:
        return {
            "status": "error",
            "message": f"Could not retrieve OpenF1 data: {exc}",
        }
    except (KeyError, ValueError, TypeError) as exc:
        return {
            "status": "error",
            "message": f"OpenF1 returned unexpected data: {exc}",
        }
