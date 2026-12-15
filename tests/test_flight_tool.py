from unittest.mock import patch, Mock

import requests

from tools.flight_tool import search_flights


def test_search_flights_success_via_aviationstack():
    fake_response = Mock(status_code=200)
    fake_response.json.return_value = {
        "data": [{
            "airline": {"name": "PIA"},
            "departure": {"airport": "Lahore"},
            "arrival": {"airport": "Karachi"},
            "flight_status": "scheduled",
        }]
    }
    fake_response.raise_for_status = Mock()

    with patch("tools.flight_tool.requests.get", return_value=fake_response):
        result = search_flights.invoke({"origin": "Lahore", "destination": "Karachi"})

    assert "PIA" in result


def test_search_flights_falls_back_to_web_search_on_api_down():
    # requests.get raises requests.RequestException subclasses on real network failures
    # (timeouts, connection errors) — AviationStack still resolves LHE/KHI as real airports,
    # but if the API itself is unreachable, the tool should fall back to a web search instead
    # of just returning an error.
    fake_web_results = {"results": [{"title": "PIA Lahore-Karachi flights", "url": "https://x", "content": "..."}]}
    with patch("tools.flight_tool.requests.get", side_effect=requests.exceptions.ConnectionError("timeout")), \
         patch("tools.flight_tool.tavily_client.search", return_value=fake_web_results):
        result = search_flights.invoke({"origin": "Lahore", "destination": "Karachi"})

    assert "PIA Lahore-Karachi flights" in result


def test_search_flights_unresolvable_route_uses_web_search():
    # "Morocco" is a country, not a specific airport pair AviationStack can query directly —
    # it's mapped to a primary airport (CMN), so this still resolves and can hit AviationStack.
    # A genuinely unmapped, non-IATA place should skip straight to the web search fallback.
    fake_web_results = {"results": [{"title": "Flights to Neverland", "url": "https://x", "content": "..."}]}
    with patch("tools.flight_tool.tavily_client.search", return_value=fake_web_results) as mock_search:
        result = search_flights.invoke({"origin": "Los Angeles", "destination": "Neverland"})

    mock_search.assert_called_once()
    assert "Flights to Neverland" in result
