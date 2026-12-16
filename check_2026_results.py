from backend.app.services.jolpica_service import JolpicaService

service = JolpicaService()
result = service.get_completed_races(2026)

print("Status:", result.get("status"))
print("Completed races:", result.get("completed_count"))
print()

for race in result.get("races", []):
    print(
        "Round", race["round"],
        "-", race["race_name"],
        "| Winner:", race["winner"],
        "| Team:", race["team"]
    )
