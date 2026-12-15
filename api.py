"""FastAPI backend wrapping the LangGraph multi-agent travel graph from main.py.

Exposes the graph over HTTP for the Next.js frontend:
  - POST /plan/stream   Server-Sent Events stream of every agent node as it executes
                        (supervisor routing, parallel flight/hotel/policy agents, itinerary,
                        critic verdicts/revisions) — this is what lets the UI show the
                        orchestration happening live instead of a single opaque "loading" spinner.
  - POST /plan/approve  Resumes a run that paused at the human-in-the-loop booking_agent gate.
  - GET  /health        Basic liveness check.
"""
import json
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from langchain_core.messages import HumanMessage

from main import app as travel_graph

api = FastAPI(title="Multi-Agent Travel Booking API")

# CORS — Next.js dev server by default, plus an optional production frontend origin
# (set FRONTEND_ORIGIN when this API is deployed, e.g. to your Vercel domain).
_allowed_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
if os.getenv("FRONTEND_ORIGIN"):
    _allowed_origins.append(os.getenv("FRONTEND_ORIGIN"))

api.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TravelRequest(BaseModel):
    query: str
    thread_id: str = "default_user"


class ApproveRequest(BaseModel):
    thread_id: str
    approve: bool


# LangGraph message objects (AIMessage/ToolMessage/...) aren't JSON-serializable as-is —
# reduce every state update to plain strings/lists/bools/ints before it goes over the wire.
def _serialize_update(node_name: str, update: dict) -> dict:
    safe = {}
    for key, value in update.items():
        if key == "messages":
            safe["messages"] = [getattr(m, "content", str(m)) for m in value]
        else:
            safe[key] = value
    return {"node": node_name, "update": safe}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _event_generator(query: str, thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "messages": [HumanMessage(content=query)],
        "user_query": query,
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
    }

    try:
        for chunk in travel_graph.stream(initial_state, config=config, stream_mode="updates"):
            for node_name, update in chunk.items():
                # LangGraph emits a special "__interrupt__" chunk right at the interrupt_before
                # point whose value is a tuple of Interrupt objects, not a state-update dict —
                # skip it here, __awaiting_approval__ (below) already communicates the pause.
                if not isinstance(update, dict):
                    continue
                yield _sse(_serialize_update(node_name, update))

        # The graph is compiled with interrupt_before=["booking_agent"] — once the stream
        # above ends, either it finished naturally or it's paused waiting for human approval.
        pending = travel_graph.get_state(config).next
        if "booking_agent" in pending:
            yield _sse({"node": "__awaiting_approval__", "update": {}})
        else:
            yield _sse({"node": "__done__", "update": {}})
    except Exception as e:
        yield _sse({"node": "__error__", "update": {"error": str(e)}})


@api.post("/plan/stream")
def plan_stream(req: TravelRequest):
    return StreamingResponse(
        _event_generator(req.query, req.thread_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@api.post("/plan/approve")
def plan_approve(req: ApproveRequest):
    config = {"configurable": {"thread_id": req.thread_id}}

    if not req.approve:
        return {"status": "cancelled"}

    final_state = travel_graph.invoke(None, config=config)
    return {
        "status": "confirmed",
        "final_message": final_state["messages"][-1].content,
    }


@api.get("/health")
def health():
    return {"status": "ok"}
