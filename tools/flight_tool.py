import os
from typing import Optional

import requests
from langchain_core.tools import tool
from tavily import TavilyClient
from dotenv import load_dotenv

load_dotenv()
AVIATIONSTACK_API_KEY = os.getenv("AVIATIONSTACK_API_KEY")
tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

# City/country name -> IATA code of its main airport. AviationStack's /v1/flights endpoint
# only accepts real airport IATA codes, not free-text place names, and truncating a name to
# its first 3 letters does NOT reliably produce one (e.g. "Lahore"[:3] = "LAH" but the real
# code is "LHE"). Country-level destinations ("Morocco") aren't airports at all, so they're
# mapped here to that country's primary international gateway.
_PLACE_TO_IATA = {
    "lahore": "LHE", "karachi": "KHI", "islamabad": "ISB", "peshawar": "PEW",
    "quetta": "UET", "multan": "MUX", "faisalabad": "LYP", "sialkot": "SKT",
    "pakistan": "KHI",
    "dubai": "DXB", "abu dhabi": "AUH", "sharjah": "SHJ", "doha": "DOH",
    "qatar": "DOH", "uae": "DXB",
    "london": "LHR", "uk": "LHR", "united kingdom": "LHR",
    "new york": "JFK", "los angeles": "LAX", "usa": "JFK", "united states": "JFK",
    "paris": "CDG", "france": "CDG",
    "istanbul": "IST", "turkey": "IST",
    "riyadh": "RUH", "jeddah": "JED", "saudi arabia": "JED",
    "delhi": "DEL", "mumbai": "BOM", "india": "DEL",
    "bangkok": "BKK", "thailand": "BKK",
    "singapore": "SIN",
    "toronto": "YYZ", "canada": "YYZ",
    "beijing": "PEK", "china": "PEK",
    "tokyo": "HND", "japan": "HND",
    "kuala lumpur": "KUL", "malaysia": "KUL",
    "jakarta": "CGK", "indonesia": "CGK",
    "morocco": "CMN", "casablanca": "CMN", "marrakech": "RAK",
    "egypt": "CAI", "cairo": "CAI",
    "spain": "MAD", "madrid": "MAD", "barcelona": "BCN",
    "italy": "FCO", "rome": "FCO",
    "germany": "FRA", "frankfurt": "FRA",
    "south africa": "JNB", "johannesburg": "JNB",
    "australia": "SYD", "sydney": "SYD",
}


def _resolve_iata(place: str) -> Optional[str]:
    key = place.strip().lower()
    if key in _PLACE_TO_IATA:
        return _PLACE_TO_IATA[key]
    stripped = place.strip().upper()
    if len(stripped) == 3 and stripped.isalpha():
        return stripped  # already an IATA code
    return None  # unresolvable — caller falls back to web search


def _fetch_from_aviationstack(dep_iata: str, arr_iata: str) -> list[dict]:
    params = {
        "access_key": AVIATIONSTACK_API_KEY,
        "dep_iata": dep_iata,
        "arr_iata": arr_iata,
        "limit": 5,
    }
    # AviationStack's free tier only serves plain HTTP (HTTPS requires a paid plan), and one
    # transient connection error shouldn't sink a route that's otherwise resolvable — retry once.
    last_exc = None
    for _ in range(2):
        try:
            response = requests.get("http://api.aviationstack.com/v1/flights", params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            if "error" in data:
                raise RuntimeError(data["error"].get("message", "Unknown AviationStack error"))
            flights = []
            for flight in data.get("data", [])[:5]:
                flights.append({
                    "airline": flight.get("airline", {}).get("name", "N/A"),
                    "departure": flight.get("departure", {}).get("airport", "N/A"),
                    "arrival": flight.get("arrival", {}).get("airport", "N/A"),
                    "status": flight.get("flight_status", "N/A"),
                })
            return flights
        except Exception as e:
            last_exc = e
    raise last_exc


def _fallback_web_search(origin: str, destination: str, date: Optional[str]) -> str:
    query = f"flights from {origin} to {destination}" + (f" on {date}" if date else "")
    try:
        response = tavily_client.search(query=query, max_results=5)
    except Exception as e:
        return f"Flight search failed: {e}"

    results = []
    for i, r in enumerate(response.get("results", []), 1):
        title = r.get("title", "N/A")
        url = r.get("url", "N/A")
        snippet = r.get("content", "").strip()
        if len(snippet) > 300:
            snippet = snippet[:300].rsplit(".", 1)[0] + "..."
        results.append(f"{i}. **{title}**\nURL: {url}\nSnippet: {snippet}\n")

    return "\n\n".join(results) if results else f"No flight results found for {origin} -> {destination}."


@tool
def search_flights(origin: str, destination: str, date: Optional[str] = None) -> str:
    """Search for real flights between two places, preferring live real-time flight status
    data (AviationStack) and falling back to a web search when the route can't be resolved
    to specific airports.

    Args:
        origin: Departure city, airport, or country as given by the user (e.g. "Los Angeles").
        destination: Arrival city, airport, or country as given by the user (e.g. "Morocco").
        date: Optional travel date or date range, e.g. "2026-08-01" or "next month".
    """
    dep_iata = _resolve_iata(origin)
    arr_iata = _resolve_iata(destination)

    if dep_iata and arr_iata:
        try:
            flights = _fetch_from_aviationstack(dep_iata, arr_iata)
            if flights:
                return str(flights)
            # Resolved to real airports but AviationStack has no live flights on that exact
            # pair right now (common for less-trafficked routes) — web search still helps.
        except Exception:
            pass  # AviationStack unreachable/erroring — fall through to web search below

    return _fallback_web_search(origin, destination, date)
