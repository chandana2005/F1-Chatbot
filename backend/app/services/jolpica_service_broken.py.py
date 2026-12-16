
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

            # Handle responses without pagination metadata.
            # Process the available response as a single page.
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
                        "message": (
                            "Jolpica returned invalid pagination metadata."
                        ),
                    }

                if total_records is None:
                    total_records = reported_total

            if total_records < 0:
                return {
                    "status": "error",
                    "message": (
                        "Jolpica returned an invalid total record count."
                    ),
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

            offset += page_limit

            # Stop when all reported records have been requested.
            if offset >= total_records:
                break

            # Prevent silently returning incomplete data.
            if page_records == 0:
                return {
                    "status": "error",
                    "message": (
                        "Jolpica returned incomplete paginated results. "
                        "Unable to verify the complete season."
                    ),
                }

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
