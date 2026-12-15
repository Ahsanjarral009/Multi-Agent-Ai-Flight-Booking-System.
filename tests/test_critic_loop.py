"""Verifies the critic_agent / route_after_critic revision loop behaves correctly:
   - rejects send the run back to itinerary_agent for another pass
   - the loop is capped at 2 revisions so a stubborn critic can never infinite-loop
   - an approval on any pass routes straight to final_agent
"""
import uuid
from types import SimpleNamespace

import main


# --- Pure routing-logic tests (no LLM, no graph — just the state machine) -----------------

def test_route_after_critic_rejects_when_not_approved_and_under_cap():
    state = {"approved": False, "revision_count": 1}
    assert main.route_after_critic(state) == "itinerary_agent"


def test_route_after_critic_approves_short_circuits_immediately():
    state = {"approved": True, "revision_count": 1}
    assert main.route_after_critic(state) == "final_agent"


def test_route_after_critic_caps_at_two_revisions_even_if_rejected():
    state = {"approved": False, "revision_count": 2}
    assert main.route_after_critic(state) == "final_agent"


# --- Full-graph integration test — proves the loop actually executes inside LangGraph ------

def test_critic_loop_runs_through_graph_then_terminates(monkeypatch):
    call_count = {"n": 0}

    class FakeCriticLLM:
        def invoke(self, _messages):
            call_count["n"] += 1
            # Reject on the first pass, approve on the second — proves the graph actually
            # loops itinerary_agent -> critic_agent -> itinerary_agent -> critic_agent -> final_agent.
            approved = call_count["n"] >= 2
            return SimpleNamespace(approved=approved, feedback="" if approved else "over budget, try again")

    class FakeRouterLLM:
        def invoke(self, _messages):
            # Skip flight/hotel/policy specialists entirely for this test — only the critic loop matters.
            return SimpleNamespace(next_agents=[])

    # critic_llm / router_llm are pydantic Runnables — their .invoke can't be monkeypatched
    # in place, so swap the whole module-level object instead (critic_agent/supervisor look
    # it up by name at call time, so this is picked up transparently).
    monkeypatch.setattr(main, "critic_llm", FakeCriticLLM())
    monkeypatch.setattr(main, "router_llm", FakeRouterLLM())

    thread_id = f"test_critic_loop_{uuid.uuid4().hex}"
    config = {"configurable": {"thread_id": thread_id}}

    result = main.app.invoke({
        "messages": [main.HumanMessage(content="Plan a cheap 2 day trip to Karachi")],
        "user_query": "Plan a cheap 2 day trip to Karachi",
        "flight_results": "",
        "hotel_results": "",
        "itinerary": "",
        "llm_calls": 0,
        "next_agents": [],
        "critic_feedback": "",
        "approved": False,
        "revision_count": 0,
        "scratchpad": [],
        "policy_notes": "",
    }, config=config)

    assert call_count["n"] == 2, "critic should have been called exactly twice (reject, then approve)"
    assert result["approved"] is True
    assert result["revision_count"] == 2
