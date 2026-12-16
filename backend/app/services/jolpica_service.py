"""
Jolpica-F1 Service for F1 Chatbot.

Centralizes HTTP communication with the Jolpica-F1 API.
Provides season schedules, completed race verification,
race identification, and previous/upcoming race resolution.
"""

from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Union

import httpx

from backend.app.config import settings


logger = logging.getLogger(__name__)

DEFAULT_JOLPICA_BASE = "https://api.jolpi.ca/ergast/f1"

BASE_URL = (
    getattr(settings, "jolpica_base_url", None)
    or DEFAULT_JOLPICA_BASE
).rstrip("/") + "/"

REQUEST_TIMEOUT = getattr(settings, "api_timeout_seconds", 12.0)


class JolpicaService:
    """Service client for interacting with the Jolpica-F1 API."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: float = REQUEST_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout

    # ---------------------------------------------------------
    # 1. HTTP REQUEST HANDLING
    # ---------------------------------------------------------

    def _request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Perform an HTTP GET request and return a standardized response."""

        clean_endpoint = endpoint.lstrip("/")
        url = f"{self.base_url}{clean_endpoint}"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, params=params)

            response.raise_for_status()

            try:
                json_data = response.json()
            except ValueError:
                logger.error("Jolpica returned invalid JSON: %s", url)
                return {
                    "status": "error",
                    "message": "Jolpica returned an invalid JSON response.",
                }

            if not isinstance(json_data, dict):
                return {
                    "status": "error",
                    "message": "Jolpica returned an unexpected response format.",
                }

            return {
                "status": "success",
                "data": json_data,
            }

        except httpx.TimeoutException:
            logger.warning("Jolpica request timed out: %s", url)
            return {
                "status": "error",
                "message": (
                    f"Jolpica API request timed out "
                    f"after {self.timeout} seconds."
                ),
            }

        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code

            logger.warning(
                "Jolpica HTTP error %s for %s",
                status_code,
                url,
            )

            return {
                "status": "error",
                "message": (
                    f"Jolpica API returned HTTP "
                    f"status {status_code}."
                ),
            }

        except httpx.RequestError as exc:
            logger.error(
                "Network error reaching Jolpica: %s",
                exc,
            )

            return {
                "status": "error",
                "message": "Could not connect to the Jolpica API.",
            }

        except Exception:
            logger.exception(
                "Unexpected error during Jolpica request: %s",
                url,
            )

            return {
                "status": "error",
                "message": "An unexpected API error occurred.",
            }

    # ---------------------------------------------------------
    # 2. SEASON VALIDATION
    # ---------------------------------------------------------

    @staticmethod
    def _validate_year(
        year: Union[int, str],
    ) -> Optional[str]:
        """Validate a season year."""

        # bool is a subclass of int in Python.
        # Therefore, True and False must be rejected explicitly.
        if isinstance(year, bool):
            return "Season year must be an integer or 'current'."

        if isinstance(year, str):
            cleaned = year.strip().lower()

            if cleaned == "current":
                return None

            try:
                year_int = int(cleaned)
            except ValueError:
                return (
                    f"Invalid season format: '{year}'. "
                    "Use an integer year or 'current'."
                )

            if year_int < 1950:
                return (
                    f"Invalid season year: {year_int}. "
                    "F1 championship seasons began in 1950."
                )

            return None

        if isinstance(year, int):
            if year < 1950:
                return (
                    f"Invalid season year: {year}. "
                    "F1 championship seasons began in 1950."
                )

            return None

        return (
            "Invalid season type. "
            "Use an integer year or 'current'."
        )

    # ---------------------------------------------------------
    # 3. DATE PARSING
    # ---------------------------------------------------------

    @staticmethod
    def parse_race_datetime(
        race_data: Dict[str, Any],
    ) -> Optional[datetime]:
        """
        Parse a race date/time into timezone-aware UTC.

        Returns None if the date cannot be parsed.
        """

        date_str = race_data.get("date")

        if not date_str:
            return None

        time_str = race_data.get("time")

        try:
            if time_str:
                combined = f"{date_str}T{time_str}"

                # Handles UTC Z suffix and offsets.
                dt = datetime.fromisoformat(
                    combined.replace("Z", "+00:00")
                )

                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)

                return dt.astimezone(timezone.utc)

            # If no race time is supplied, use midnight UTC.
            dt = datetime.strptime(
                date_str,
                "%Y-%m-%d",
            ).replace(tzinfo=timezone.utc)

            return dt

        except (ValueError, TypeError):
            return None

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize text for race-name matching."""

        return " ".join(
            re.findall(r"[a-z0-9]+", text.lower())
        )

    # ---------------------------------------------------------
    # 4. GET SEASON SCHEDULE
    # ---------------------------------------------------------

    def get_f1_schedule(
        self,
        year: Union[int, str] = "current",
    ) -> Dict[str, Any]:
        """Retrieve a season's calendar."""

        validation_error = self._validate_year(year)

        if validation_error:
            return {
                "status": "error",
                "message": validation_error,
            }

        year_param = str(year).strip().lower()

        res = self._request(
            f"{year_param}.json",
            params={"limit": 100},
        )

        if res.get("status") != "success":
            return res

        data = res.get("data", {})

        race_table = (
            data.get("MRData", {})
            .get("RaceTable", {})
        )

        raw_races = race_table.get("Races", [])

        if not isinstance(raw_races, list) or not raw_races:
            return {
                "status": "not_found",
                "message": (
                    f"No schedule found for season "
                    f"'{year_param}'."
                ),
            }

        extracted_races = []

        for race in raw_races:
            circuit = race.get("Circuit", {})
            location = circuit.get("Location", {})

            try:
                round_number = int(race["round"])
            except (ValueError, TypeError, KeyError):
                logger.warning(
                    "Skipping race with invalid round: %s",
                    race,
                )
                continue

            season_value = race.get("season", year_param)

            try:
                season_value = int(season_value)
            except (ValueError, TypeError):
                pass

            extracted_races.append({
                "season": season_value,
                "round": round_number,
                "race_name": race.get(
                    "raceName",
                    "Unknown Grand Prix",
                ),
                "circuit_id": circuit.get(
                    "circuitId",
                    "unknown",
                ),
                "circuit_name": circuit.get(
                    "circuitName",
                    "Unknown Circuit",
                ),
                "locality": location.get(
                    "locality",
                    "",
                ),
                "country": location.get(
                    "country",
                    "",
                ),
                "date": race.get("date", ""),
                "time_utc": race.get("time", ""),
            })

        extracted_races.sort(
            key=lambda race: race["round"]
        )

        if not extracted_races:
            return {
                "status": "error",
                "message": (
                    "The API returned a calendar, "
                    "but no valid race entries were found."
                ),
            }

        return {
            "status": "success",
            "season": race_table.get(
                "season",
                str(year),
            ),
            "total_rounds": len(extracted_races),
            "races": extracted_races,
        }

    # ---------------------------------------------------------
    # 5. GET VERIFIED COMPLETED RACES
    # ---------------------------------------------------------

    
    def get_completed_races(
        self,
        year: Union[int, str] = "current",
    ) -> Dict[str, Any]:
        """
        Retrieve all races with recorded race results.

        Uses pagination because Jolpica limits the number of
        result records returned in a single API request.

        Combines driver results belonging to the same race.
        """

        validation_error = self._validate_year(year)

        if validation_error:
            return {
                "status": "error",
                "message": validation_error,
            }

        year_param = str(year).strip().lower()

        endpoint = f"{year_param}/results.json"

        page_limit = 100
        offset = 0
        total_records = None

        races_by_round = {}

        while True:

            res = self._request(
                endpoint,
                params={
                    "limit": page_limit,
                    "offset": offset,
                },
            )

            if res.get("status") != "success":
                return res

            data = res.get("data", {})

            mr_data = data.get("MRData", {})
            race_table = mr_data.get("RaceTable", {})

            raw_races = race_table.get("Races", [])

            if not isinstance(raw_races, list):
                return {
                    "status": "error",
                    "message": "Jolpica returned invalid race results.",
                }

            # Some test fixtures or older responses may not include
            # pagination metadata. In that case, process this page
            # as a single response.
            if "total" not in mr_data:
                total_records = sum(
                    len(race.get("Results", []))
                    for race in raw_races
                    if isinstance(race.get("Results", []), list)
                )

                if total_records == 0:
                    break

            else:
                try:
                    reported_total = int(mr_data["total"])
                except (ValueError, TypeError):
                    return {
                        "status": "error",
                        "message": "Jolpica returned invalid pagination metadata.",
                    }

                if total_records is None:
                    total_records = reported_total

            if total_records < 0:
                return {
                    "status": "error",
                    "message": "Jolpica returned an invalid total record count.",
                }

            if total_records == 0:
                break

            page_records = 0

            for race in raw_races:

                results = race.get("Results", [])

                if not isinstance(results, list):
                    continue

                if not results:
                    continue

                try:
                    round_number = int(race["round"])
                except (ValueError, TypeError, KeyError):
                    continue

                page_records += len(results)

                if round_number not in races_by_round:
                    races_by_round[round_number] = {
                        **race,
                        "Results": list(results),
                    }
                else:
                    # Pagination may split one race across pages.
                    races_by_round[round_number]["Results"].extend(
                        results
                    )

            
            # Prevent silently returning incomplete data.
            if page_records == 0:
                return {
                    "status": "error",
                    "message": (
                        "Jolpica returned incomplete paginated results. "
                        "Unable to verify the complete season."
                    ),
                }

            offset += page_limit

            # Stop when all reported records have been requested.
            if offset >= total_records:
                break

        completed = []

        for race in races_by_round.values():

            results = race.get("Results", [])

            if not results:
                continue

            winner_entry = next(
                (
                    result
                    for result in results
                    if result.get("position") == "1"
                ),
                results[0],
            )

            driver = winner_entry.get("Driver", {})

            winner_name = (
                f"{driver.get('givenName', '')} "
                f"{driver.get('familyName', '')}"
            ).strip()

            constructor = winner_entry.get(
                "Constructor",
                {},
            )

            circuit = race.get("Circuit", {})
            location = circuit.get("Location", {})

            try:
                round_number = int(race["round"])
            except (ValueError, TypeError, KeyError):
                continue

            completed.append({
                "season": race.get("season", year_param),
                "round": round_number,
                "race_name": race.get("raceName", ""),
                "circuit_name": circuit.get(
                    "circuitName",
                    "",
                ),
                "country": location.get(
                    "country",
                    "",
                ),
                "date": race.get("date", ""),
                "winner": winner_name or "Unknown",
                "team": constructor.get(
                    "name",
                    "Unknown Team",
                ),
                "classified_finishers": len(results),
            })

        completed.sort(
            key=lambda race: race["round"]
        )

        return {
            "status": "success",
            "season": race_table.get(
                "season",
                str(year),
            ),
            "completed_count": len(completed),
            "races": completed,
        }

    # ---------------------------------------------------------
    # 6. GET LATEST COMPLETED RACE
    # ---------------------------------------------------------

    def get_latest_completed_race(
        self,
        year: Union[int, str] = "current",
    ) -> Dict[str, Any]:
        """Return the latest race with verified results."""

        completed_res = self.get_completed_races(year)

        if completed_res.get("status") != "success":
            return completed_res

        races = completed_res.get("races", [])

        if not races:
            return {
                "status": "not_found",
                "message": (
                    f"No completed races with verified "
                    f"results found for season '{year}'."
                ),
            }

        # Do not rely on the API's array order.
        latest_race = max(
            races,
            key=lambda race: (
                race.get("round", 0),
                race.get("date", ""),
            ),
        )

        return {
            "status": "success",
            "race": latest_race,
        }

    # ---------------------------------------------------------
    # 7. GET NEXT UPCOMING RACE
    # ---------------------------------------------------------

    def get_next_scheduled_race(
        self,
        year: Union[int, str] = "current",
    ) -> Dict[str, Any]:
        """
        Find the next race that is scheduled in the future
        and does not have verified results.

        Past-dated races without results are NOT automatically
        considered upcoming. They are reported as unresolved.
        """

        schedule_res = self.get_f1_schedule(year)

        if schedule_res.get("status") != "success":
            return schedule_res

        all_races = schedule_res.get("races", [])

        if not all_races:
            return {
                "status": "not_found",
                "message": (
                    f"No schedule found for season '{year}'."
                ),
            }

        completed_res = self.get_completed_races(year)

        # IMPORTANT:
        # Never assume no races are completed when the API fails.
        if completed_res.get("status") != "success":
            return {
                "status": "error",
                "message": (
                    "Could not verify completed races. "
                    "Unable to safely identify the next race."
                ),
                "details": completed_res.get("message"),
            }

        completed_rounds = {
            race["round"]
            for race in completed_res.get("races", [])
        }

        now = datetime.now(timezone.utc)
        today_utc = now.date()

        unresolved_past_races = []
        upcoming_races = []

        for race in all_races:
            round_number = race["round"]

            if round_number in completed_rounds:
                continue

            race_datetime = self.parse_race_datetime(race)

            if race_datetime is None:
                unresolved_past_races.append({
                    **race,
                    "reason": "Missing or invalid race date.",
                })
                continue

            race_date = race_datetime.date()

            # Future race date.
            if race_date > today_utc:
                upcoming_races.append(race)
                continue

            # Race scheduled for today.
            if race_date == today_utc:
                # If the exact time is provided, compare times.
                if race.get("time_utc"):
                    if race_datetime > now:
                        upcoming_races.append(race)
                    else:
                        unresolved_past_races.append({
                            **race,
                            "reason": (
                                "Scheduled time has passed, "
                                "but no results are recorded."
                            ),
                        })
                else:
                    # Time is unknown. Don't assume the race
                    # has already happened.
                    upcoming_races.append(race)

                continue

            # Past date without verified results:
            # Could be cancelled, postponed, or missing data.
            unresolved_past_races.append({
                **race,
                "reason": (
                    "Scheduled date has passed, "
                    "but no verified race results exist."
                ),
            })

        upcoming_races.sort(
            key=lambda race: (
                self.parse_race_datetime(race)
                or datetime.max.replace(
                    tzinfo=timezone.utc
                )
            )
        )

        if upcoming_races and not unresolved_past_races:
            return {
                "status": "success",
                "next_race": upcoming_races[0],
                "completed_rounds_count": len(
                    completed_rounds
                ),
                "total_season_rounds": len(all_races),
                "unresolved_races": unresolved_past_races,
            }

        if unresolved_past_races:
            return {
                "status": "uncertain",
                "message": (
                    "No verified upcoming race was found. "
                    "Some scheduled races have passed without "
                    "official results. They may have been "
                    "cancelled, postponed, or missing data."
                ),
                "unresolved_races": unresolved_past_races,
                "completed_rounds_count": len(
                    completed_rounds
                ),
                "total_season_rounds": len(all_races),
            }

        if len(completed_rounds) >= len(all_races):
            return {
                "status": "completed",
                "message": (
                    f"All scheduled races for season "
                    f"'{year}' have verified results."
                ),
                "total_season_rounds": len(all_races),
            }

        return {
            "status": "not_found",
            "message": (
                "Could not identify an upcoming race "
                "from the available calendar data."
            ),
        }

    # ---------------------------------------------------------
    # 8. FIND RACE BY NAME
    # ---------------------------------------------------------

    def find_round_by_name(
        self,
        query: str,
        year: Union[int, str] = "current",
    ) -> Dict[str, Any]:
        """
        Resolve a Grand Prix using race, circuit, city,
        country, or circuit ID.

        Avoids substring matches such as 'Spa' matching
        'Spanish Grand Prix'.
        """

        if not isinstance(query, str) or not query.strip():
            return {
                "status": "error",
                "message": "Search query cannot be empty.",
            }

        schedule_res = self.get_f1_schedule(year)

        if schedule_res.get("status") != "success":
            return schedule_res

        races = schedule_res.get("races", [])

        clean_query = self._normalize_text(query)

        if not clean_query:
            return {
                "status": "error",
                "message": (
                    "Search query contains no valid characters."
                ),
            }

        query_tokens = set(clean_query.split())

        matches = []

        for race in races:
            searchable_fields = [
                race.get("race_name", ""),
                race.get("circuit_name", ""),
                race.get("circuit_id", ""),
                race.get("locality", ""),
                race.get("country", ""),
            ]

            normalized_fields = [
                self._normalize_text(field)
                for field in searchable_fields
                if field
            ]

            # Exact normalized field match.
            exact_match = any(
                clean_query == field
                for field in normalized_fields
            )

            # Token match prevents "Spa" matching "Spanish".
            token_match = any(
                query_tokens.issubset(
                    set(field.split())
                )
                for field in normalized_fields
            )

            if exact_match or token_match:
                matches.append(race)

        if not matches:
            return {
                "status": "not_found",
                "query": query,
                "season": schedule_res.get("season"),
                "message": (
                    f"No race matching '{query}' found "
                    f"in the {schedule_res.get('season')} calendar."
                ),
            }

        if len(matches) == 1:
            return {
                "status": "success",
                "match": matches[0],
            }

        return {
            "status": "multiple_matches",
            "query": query,
            "count": len(matches),
            "matches": matches,
            "message": (
                "Multiple races matched. "
                "Please specify the Grand Prix, circuit, "
                "city, or country."
            ),
        }


# ---------------------------------------------------------
# SINGLETON SERVICE
# ---------------------------------------------------------

jolpica_service = JolpicaService()