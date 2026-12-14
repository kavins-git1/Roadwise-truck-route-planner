import json
from datetime import UTC, datetime, timedelta
from math import isfinite

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .providers import PlaceNotFound, ProviderError
from .trips import MAX_DEPARTURE, MIN_DEPARTURE_GRACE, plan_trip


@require_GET
def index(request):
    entry = settings.FRONTEND_DIST / "index.html"
    if entry.is_file():
        return FileResponse(entry.open("rb"), content_type="text/html")
    return HttpResponse("Build the React app or open the Vite development server.", status=503)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


# This anonymous, read-only computation accepts JSON only and sets no cookies.
@csrf_exempt
@require_POST
def trips(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Send a JSON trip request."}, status=415)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError
    except (ValueError, UnicodeError):
        return JsonResponse({"error": "The trip request is not valid JSON."}, status=400)

    demo = payload.get("mode") == "demo"
    origin, destination = (payload.get(field, "") for field in ("origin", "destination"))
    if not demo and not all(isinstance(place, str) and 2 <= len(place.strip()) <= 120 for place in (origin, destination)):
        return JsonResponse({"error": "Enter an origin and destination (2–120 characters each)."}, status=400)
    try:
        load = payload.get("load")
        if type(load) not in (int, float) or not isfinite(load) or not 0 <= load <= 250_000:
            raise ValueError
    except (ValueError, OverflowError):
        return JsonResponse({"error": "Enter a load weight between 0 and 250,000 pounds."}, status=400)
    spacing = payload.get("spacing")
    if type(spacing) is not int or spacing not in (10, 25, 50):
        return JsonResponse({"error": "Select a checkpoint interval of 10, 25, or 50 miles."}, status=400)

    now = datetime.now(UTC)
    try:
        raw_departure = payload.get("departure")
        departure = now + timedelta(hours=1) if demo and not raw_departure else datetime.fromisoformat(raw_departure)
        if departure.utcoffset() is None:
            raise ValueError
        departure = departure.astimezone(UTC)
        if not now - MIN_DEPARTURE_GRACE <= departure <= now + MAX_DEPARTURE:
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        return JsonResponse({"error": "Choose a departure with a time zone, between now and seven days ahead."}, status=400)
    try:
        result = plan_trip(
            origin.strip() if not demo else "", destination.strip() if not demo else "",
            departure, load, spacing, now, demo,
            browser_weather=payload.get("browser_weather"),
        )
    except (PlaceNotFound, ValueError) as error:
        return JsonResponse({"error": str(error)}, status=422)
    except ProviderError as error:
        return JsonResponse({"error": str(error)}, status=502)
    return JsonResponse(result)


urlpatterns = [
    path("", index),
    path("api/health/", health),
    path("api/trips/", trips),
]
