"""
Unit and integration tests for JolpicaService.
Tests calendar retrieval, race resolution by name, verified race completion,
and error handling.
"""

import unittest
from unittest.mock import MagicMock, patch
from backend.app.services.jolpica_service import JolpicaService, jolpica_service


class TestJolpicaServiceUnit(unittest.TestCase):
    """
    Unit tests for JolpicaService business logic with mocked HTTP responses.
    """

    def setUp(self):
        self.service = JolpicaService(base_url="https://api.jolpi.ca/ergast/f1", timeout=5.0)

    def test_validate_year(self):
        # Valid cases
        self.assertIsNone(self.service._validate_year("current"))
        self.assertIsNone(self.service._validate_year("2024"))
        self.assertIsNone(self.service._validate_year(2023))

        # Invalid cases
        self.assertIsNotNone(self.service._validate_year(1949))
        self.assertIsNotNone(self.service._validate_year("invalid_year"))
        self.assertIsNotNone(self.service._validate_year(None))

    @patch.object(JolpicaService, "_request")
    def test_get_f1_schedule_success(self, mock_request):
        mock_request.return_value = {
            "status": "success",
            "data": {
                "MRData": {
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Circuit": {
                                    "circuitId": "bahrain",
                                    "circuitName": "Bahrain International Circuit",
                                    "Location": {"locality": "Sakhir", "country": "Bahrain"}
                                },
                                "date": "2024-03-02",
                                "time": "15:00:00Z"
                            },
                            {
                                "season": "2024",
                                "round": "2",
                                "raceName": "Saudi Arabian Grand Prix",
                                "Circuit": {
                                    "circuitId": "jeddah",
                                    "circuitName": "Jeddah Corniche Circuit",
                                    "Location": {"locality": "Jeddah", "country": "Saudi Arabia"}
                                },
                                "date": "2024-03-09",
                                "time": "17:00:00Z"
                            }
                        ]
                    }
                }
            }
        }

        result = self.service.get_f1_schedule(2024)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["season"], "2024")
        self.assertEqual(result["total_rounds"], 2)
        self.assertEqual(result["races"][0]["race_name"], "Bahrain Grand Prix")
        self.assertEqual(result["races"][1]["round"], 2)

    @patch.object(JolpicaService, "_request")
    def test_get_completed_races_verified_by_results(self, mock_request):
        # Only round 1 has results; round 2 has empty results
        mock_request.return_value = {
            "status": "success",
            "data": {
                "MRData": {
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Circuit": {"circuitName": "Bahrain International Circuit", "Location": {"country": "Bahrain"}},
                                "date": "2024-03-02",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {"givenName": "Max", "familyName": "Verstappen"},
                                        "Constructor": {"name": "Red Bull"}
                                    }
                                ]
                            },
                            {
                                "season": "2024",
                                "round": "2",
                                "raceName": "Saudi Arabian Grand Prix",
                                "Circuit": {"circuitName": "Jeddah Corniche Circuit", "Location": {"country": "Saudi Arabia"}},
                                "date": "2024-03-09",
                                "Results": []  # Empty results -> NOT completed
                            }
                        ]
                    }
                }
            }
        }

        result = self.service.get_completed_races(2024)
        self.assertEqual(result["status"], "success")
        # Only 1 race genuinely completed
        self.assertEqual(result["completed_count"], 1)
        self.assertEqual(result["races"][0]["winner"], "Max Verstappen")

    
    @patch.object(JolpicaService, "get_completed_races")
    @patch.object(JolpicaService, "get_f1_schedule")
    def test_get_next_scheduled_race(self, mock_schedule, mock_completed):
        from datetime import datetime, timezone, timedelta

        future_date = (
            datetime.now(timezone.utc) + timedelta(days=30)
        ).date().isoformat()

        mock_schedule.return_value = {
            "status": "success",
            "season": "2099",
            "races": [
                {
                    "round": 1,
                    "race_name": "Bahrain GP",
                    "date": "2099-03-01",
                    "time_utc": "15:00:00Z",
                },
                {
                    "round": 2,
                    "race_name": "Saudi Arabian GP",
                    "date": future_date,
                    "time_utc": "15:00:00Z",
                },
                {
                    "round": 3,
                    "race_name": "Australian GP",
                    "date": "2099-03-20",
                    "time_utc": "05:00:00Z",
                },
            ],
        }

        mock_completed.return_value = {
            "status": "success",
            "races": [
                {"round": 1, "winner": "Max Verstappen"}
            ],
        }

        result = self.service.get_next_scheduled_race(2099)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["next_race"]["round"], 2)
        self.assertEqual(
            result["next_race"]["race_name"],
            "Saudi Arabian GP",
        )
    
    @patch.object(JolpicaService, "get_f1_schedule")
    @patch.object(JolpicaService, "get_completed_races")
    def test_next_race_uncertain_when_earlier_round_unresolved(
        self, mock_completed, mock_schedule
    ):
        from datetime import datetime, timezone, timedelta

        past_date = (
            datetime.now(timezone.utc) - timedelta(days=30)
        ).date().isoformat()

        future_date = (
            datetime.now(timezone.utc) + timedelta(days=30)
        ).date().isoformat()

        mock_schedule.return_value = {
            "status": "success",
            "season": "2099",
            "races": [
                {
                    "round": 1,
                    "race_name": "Bahrain GP",
                    "date": past_date,
                    "time_utc": "15:00:00Z",
                },
                {
                    "round": 2,
                    "race_name": "Saudi Arabian GP",
                    "date": future_date,
                    "time_utc": "15:00:00Z",
                },
            ],
        }

        mock_completed.return_value = {
            "status": "success",
            "races": [],
        }

        result = self.service.get_next_scheduled_race(2099)

        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(len(result["unresolved_races"]), 1)
        self.assertEqual(result["unresolved_races"][0]["round"], 1)


    @patch.object(JolpicaService, "get_f1_schedule")
    def test_find_round_by_name(self, mock_schedule):
        mock_schedule.return_value = {
            "status": "success",
            "season": "2024",
            "races": [
                {
                    "round": 12,
                    "race_name": "British Grand Prix",
                    "circuit_id": "silverstone",
                    "circuit_name": "Silverstone Circuit",
                    "locality": "Silverstone",
                    "country": "UK"
                },
                {
                    "round": 16,
                    "race_name": "Italian Grand Prix",
                    "circuit_id": "monza",
                    "circuit_name": "Autodromo Nazionale di Monza",
                    "locality": "Monza",
                    "country": "Italy"
                }
            ]
        }

        # Search by circuit name / locality
        monza_res = self.service.find_round_by_name("Monza", 2024)
        self.assertEqual(monza_res["status"], "success")
        self.assertEqual(monza_res["match"]["round"], 16)

        # Search by Grand Prix name
        silverstone_res = self.service.find_round_by_name("British", 2024)
        self.assertEqual(silverstone_res["status"], "success")
        self.assertEqual(silverstone_res["match"]["round"], 12)

        # Search for non-existent venue
        not_found = self.service.find_round_by_name("Nurburgring", 2024)
        self.assertEqual(not_found["status"], "not_found")
    
    @patch.object(JolpicaService, "_request")
    def test_get_completed_races_pagination(self, mock_request):
        """Results from multiple API pages should be collected."""

        first_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {
                                            "givenName": "Max",
                                            "familyName": "Verstappen",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        second_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "2",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "2",
                                "raceName": "Saudi Arabian Grand Prix",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {
                                            "givenName": "Sergio",
                                            "familyName": "Perez",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        mock_request.side_effect = [first_page, second_page]

        result = self.service.get_completed_races(2024)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["completed_count"], 2)
        self.assertEqual(mock_request.call_count, 2)
        self.assertEqual(result["races"][1]["winner"], "Sergio Perez")

    @patch.object(JolpicaService, "_request")
    def test_get_completed_races_split_race_across_pages(self, mock_request):
        """Results for one race split across pages should be merged."""

        first_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {
                                            "givenName": "Max",
                                            "familyName": "Verstappen",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        second_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Results": [
                                    {
                                        "position": "2",
                                        "Driver": {
                                            "givenName": "Sergio",
                                            "familyName": "Perez",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        mock_request.side_effect = [first_page, second_page]

        result = self.service.get_completed_races(2024)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["completed_count"], 1)
        self.assertEqual(result["races"][0]["classified_finishers"], 2)
        self.assertEqual(result["races"][0]["winner"], "Max Verstappen")
        self.assertEqual(mock_request.call_count, 2)

    @patch.object(JolpicaService, "_request")
    def test_get_completed_races_later_page_failure(self, mock_request):
        """A failed later page should return an error, not partial success."""

        first_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {
                                            "givenName": "Max",
                                            "familyName": "Verstappen",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        second_page = {
            "status": "error",
            "message": "Jolpica API unavailable",
        }

        mock_request.side_effect = [first_page, second_page]

        result = self.service.get_completed_races(2024)

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["message"], "Jolpica API unavailable")
        self.assertEqual(mock_request.call_count, 2)
    
    @patch.object(JolpicaService, "_request")
    def test_get_completed_races_empty_later_page(self, mock_request):
        """An empty later page should return an incomplete pagination error."""

        first_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [
                            {
                                "season": "2024",
                                "round": "1",
                                "raceName": "Bahrain Grand Prix",
                                "Results": [
                                    {
                                        "position": "1",
                                        "Driver": {
                                            "givenName": "Max",
                                            "familyName": "Verstappen",
                                        },
                                        "Constructor": {"name": "Red Bull"},
                                    }
                                ],
                            }
                        ],
                    },
                }
            },
        }

        second_page = {
            "status": "success",
            "data": {
                "MRData": {
                    "total": "200",
                    "RaceTable": {
                        "season": "2024",
                        "Races": [],
                    },
                }
            },
        }

        mock_request.side_effect = [first_page, second_page]

        result = self.service.get_completed_races(2024)

        self.assertEqual(result["status"], "error")
        self.assertIn("incomplete paginated results", result["message"].lower())
        self.assertEqual(mock_request.call_count, 2)


class TestJolpicaServiceLive(unittest.TestCase):
    """
    Live API integration tests against Jolpica-F1 (running only if network permits).
    """

    def test_live_schedule_historical(self):
        # 2023 season is historical and verified
        res = jolpica_service.get_f1_schedule(2023)
        if res.get("status") == "success":
            self.assertEqual(res["season"], "2023")
            self.assertEqual(res["total_rounds"], 22)
            # Find round by name live
            monza = jolpica_service.find_round_by_name("Monza", 2023)
            self.assertEqual(monza["status"], "success")
            self.assertEqual(monza["match"]["round"], 14)


if __name__ == "__main__":
    unittest.main()
