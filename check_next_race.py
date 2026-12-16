from backend.app.services.jolpica_service import JolpicaService

service = JolpicaService()
result = service.get_next_scheduled_race(2026)

print("Status:", result.get("status"))
print("Next race:", result)
