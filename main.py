
# State Bhanny ka liya / shared Memeory bhanny ka liya  packages for langgraph
import os
import sys
from typing import TypedDict, Annotated, Literal
import operator

# Structured-output schemas for the supervisor / critic agents
from pydantic import BaseModel, Field

sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1252 and crashes on non-Latin chars (e.g. currency symbols) in LLM output

import psycopg
#Graph creating pacakhes for langgraph
from langgraph.graph import StateGraph , START , END
#Module to connect postgres sql with langgraph for memory / history creations
from langgraph.checkpoint.postgres import PostgresSaver
#Message types for langgraph
from langchain_core.messages import (
    AnyMessage , #Each message ka type define karta hy
    HumanMessage , #User jo karta hy meesage
    AIMessage , # Reply jo AI dety hain
    SystemMessage , #prompt jo dety hain
    ToolMessage #tool ka result wapis LLM ko dene ka message type
    )

# Modeule to use Groq with langgraph
from langchain_groq import ChatGroq

# Custom created modules for this application — real @tool-decorated functions the LLM can call
from tools.tavily_tool import search_hotels
from tools.flight_tool import search_flights
from tools.policy_tool import search_policies

from dotenv import load_dotenv
load_dotenv() # Load environment variables from .env file

# Observability (LangSmith) — no code needed here beyond load_dotenv() above. LangChain's
# runtime auto-detects LANGCHAIN_TRACING_V2 / LANGCHAIN_API_KEY / LANGCHAIN_PROJECT from the
# environment and streams a trace of every node (which agent ran, which tools it called, LLM
# latency + token cost) to smith.langchain.com for each graph run — this is what let us verify
# the supervisor's parallel fan-out to flight_agent/hotel_agent was really happening, and what
# surfaced the exact malformed tool-call payload when policy_agent's Groq call failed.

#LLM
llm = ChatGroq(
    model = "llama-3.3-70b-versatile", # Specify the model to use
)

#DATABASE CONNECTION


DATABASE_URL = os.getenv("DATABASE_URL")  # Get the database URL from environment variables


#STATE CREATION For Agents / Nodes , isi format ma sare agents anser karyn ga
# next_agents / critic_feedback / approved / revision_count added for the supervisor + critic orchestration loop
# scratchpad added so every agent hands off a short note instead of raw tool output — itinerary_agent
# reasons over these summaries, and the full list doubles as a visible "reasoning trail" for demos.
# policy_notes added for the new RAG policy_agent (visa / baggage / cancellation questions).

class TravelState(TypedDict):
    messages:Annotated[list[AnyMessage],operator.add ] #operator.add append karta hy messages ko list ka end ma tanka datalos na ho Context creation  # List of messages ie human , system , ai
    user_query : str #user jo bhi type kare ga wo user query key ma jayaga
    flight_results : str #Flight agent ka results , iska input user query ka hoga
    hotel_results : str #Hotel agent ka results , iska input user query ka hoga
    itinerary : str #Final itinerary compiled from all agents hotel aget or flihjt agent ka kam check kare ga
    llm_calls : Annotated[int, operator.add]  # Count of LLM calls made — operator.add so parallel agents (flight_agent + hotel_agent running in the same fan-out step) don't collide writing this field
    next_agents : list[str] # Supervisor ka decision — konsy specialist agents chalny hain
    critic_feedback : str # Critic agent ki feedback agar itinerary reject ho
    approved : bool # Critic agent ka verdict
    revision_count : int # Kitni bar itinerary_agent -> critic_agent loop chal chuka hy
    scratchpad : Annotated[list[str], operator.add] # Shared agent-to-agent handoff notes — the reasoning trail
    policy_notes : str # RAG policy_agent ka result (visa / baggage / cancellation)


# Node Creation / Agents Creation / Each agent ka apna kam hy , jo user query ka input le ga aur apna output de ga each agent is known and node

# Specialist agent factory: builds a 2-step (LLM decides args -> tool executes) mini agent
# bound to exactly one real tool, instead of the whole graph unconditionally calling the
# tool with unstructured input. This is the "real tool calling" building block flight_agent,
# hotel_agent, and policy_agent are all made from.
# Each call also appends a short scratchpad note (agent name + truncated result) instead of
# dumping raw tool output — this is the agent-to-agent handoff / reasoning trail.
def _scratchpad_note(agent_name: str, result: str) -> str:
    snippet = result if len(result) <= 180 else result[:180] + "..."
    return f"[{agent_name}] {snippet}"


def make_tool_agent(tool_fn, result_key: str):
    bound_llm = llm.bind_tools([tool_fn])

    def node(state: TravelState):
        # Groq's tool-calling occasionally malforms its own function-call syntax and raises
        # a 400 (tool_use_failed) — retry once before giving up, so one flaky LLM call doesn't
        # crash the whole graph run.
        messages = [
            SystemMessage(content=f"You MUST call the {tool_fn.name} tool to answer this request — "
                f"do not answer from your own knowledge. Extract the right arguments from the "
                f"user's request and call {tool_fn.name} now."),
            HumanMessage(content=state["user_query"]),
        ]
        try:
            response = bound_llm.invoke(messages)
        except Exception:
            try:
                response = bound_llm.invoke(messages)
            except Exception as e:
                note = _scratchpad_note(tool_fn.name, f"tool call failed after retry: {e}")
                return {result_key: "", "llm_calls": 1, "scratchpad": [note]}

        if not response.tool_calls:
            # The LLM skipped the tool call the first time — force it once more with a
            # stronger nudge before giving up, since this was silently masking real fetch
            # failures as "no results" for both flight_agent and hotel_agent.
            retry_messages = messages + [
                AIMessage(content=response.content or ""),
                HumanMessage(content=f"You did not call {tool_fn.name}. Call it now with your best-guess arguments."),
            ]
            try:
                response = bound_llm.invoke(retry_messages)
            except Exception as e:
                note = _scratchpad_note(tool_fn.name, f"tool call failed after retry: {e}")
                return {result_key: "", "llm_calls": 1, "scratchpad": [note]}

        if not response.tool_calls:
            # LLM still refused to call the tool — keep going, don't crash.
            note = _scratchpad_note(tool_fn.name, "No tool call made.")
            return {result_key: "No tool call made.", "messages": [response], "llm_calls": 1, "scratchpad": [note]}

        call = response.tool_calls[0]
        result = tool_fn.invoke(call["args"])
        note = _scratchpad_note(tool_fn.name, str(result))
        return {
            result_key: str(result),
            "messages": [response, ToolMessage(content=str(result), tool_call_id=call["id"])],
            "llm_calls": 1,
            "scratchpad": [note],
        }

    return node


flight_agent = make_tool_agent(search_flights, "flight_results")
hotel_agent = make_tool_agent(search_hotels, "hotel_results")
policy_agent = make_tool_agent(search_policies, "policy_notes")


def itinerary_agent(state:TravelState):
    # Reasons over the scratchpad summaries the specialist agents handed off, instead of
    # re-parsing raw flight/hotel/policy JSON itself.
    trail = "\n".join(state.get("scratchpad", [])) or "No agent notes yet."

    prompt = f"""
    Create a travel itinery.
    User Query:
    {state['user_query']}

   Agent Notes (reasoning trail so far):
   {trail}

   Flight Results:
   {state['flight_results']}

   Hotel Results:
   {state['hotel_results']}

   Policy Notes:
   {state.get('policy_notes', '')}

   {"Revise this itinerary based on the critic's feedback: " + state['critic_feedback'] if state.get("critic_feedback") else ""}

    """

    response = llm.invoke([
     SystemMessage(
         content = "You are an expert travel planner"
     ),
     HumanMessage(content=prompt)
     ])

    return {
        "itinerary" : response.content ,
        "messages" :  [response],
        "llm_calls": 1,
        "scratchpad": [_scratchpad_note("itinerary_agent", response.content)],
    }


# Critic / QA agent — reviews the itinerary against the user's stated budget & constraints
# and either approves it or sends it back to itinerary_agent for revision (max 2 passes).
class CriticVerdict(BaseModel):
    approved: bool
    feedback: str = ""


critic_llm = llm.with_structured_output(CriticVerdict)


def critic_agent(state: TravelState):
    verdict = critic_llm.invoke([
        SystemMessage(content="Check if this itinerary respects the user's stated budget and "
            "constraints. Reject if it clearly overshoots budget or ignores a stated preference."),
        HumanMessage(content=f"Query: {state['user_query']}\nItinerary: {state['itinerary']}"),
    ])
    note = _scratchpad_note(
        "critic_agent",
        "approved" if verdict.approved else f"rejected — {verdict.feedback}",
    )
    return {
        "critic_feedback": verdict.feedback,
        "approved": verdict.approved,
        "revision_count": state.get("revision_count", 0) + 1,
        "llm_calls": 1,
        "scratchpad": [note],
    }


def route_after_critic(state: TravelState) -> str:
    if state["approved"] or state.get("revision_count", 0) >= 2:
        return "final_agent"
    return "itinerary_agent"  # send back for revision


# Human-in-the-loop node — represents an irreversible action (locking in / "booking" the plan).
# The graph is compiled with interrupt_before=["booking_agent"], so execution pauses right
# before this node runs and a human must explicitly approve resuming it (see __main__).
def booking_agent(state: TravelState):
    return {
        "messages": [AIMessage(content="✅ Booking confirmed and locked in.")],
        "scratchpad": [_scratchpad_note("booking_agent", "Booking finalized after human approval.")],
    }


def final_agent(state:TravelState):
      final_prompt = f"""

    Generate Final travel response.

    Flights:
    {state['flight_results']}

    Hotels:
    {state['hotel_results']}

    Itinerary:
    {state['itinerary']}


   """

      response= llm.invoke([
          HumanMessage(content=final_prompt)
      ])

      return {
            "messages":[response],
            "llm_calls": 1
      }


#Orchestration supervisor/router decides which specialist agents are needed for this query
# instead of always running flight + hotel unconditionally.
class RouteDecision(BaseModel):
    next_agents: list[Literal["flight_agent", "hotel_agent", "policy_agent"]] = Field(
        description="Which specialist agents are needed to answer this query"
    )


router_llm = llm.with_structured_output(RouteDecision)


def supervisor(state: TravelState):
    decision = router_llm.invoke([
        SystemMessage(content="Decide which specialist agents are needed: flight_agent for flight/airfare "
            "questions, hotel_agent for accommodation questions, policy_agent for visa/baggage/"
            "cancellation policy questions. Pick as many as apply — pick all three if the user "
            "asks for a full trip plan."),
        HumanMessage(content=state["user_query"]),
    ])
    note = _scratchpad_note("supervisor", f"routing to: {', '.join(decision.next_agents) or 'itinerary_agent (no specialist needed)'}")
    return {"next_agents": decision.next_agents, "scratchpad": [note]}


def route_from_supervisor(state: TravelState) -> list[str]:
    return state["next_agents"] or ["itinerary_agent"]


# Craete Graph noe for langgraph

graph = StateGraph(TravelState)

graph.add_node("supervisor", supervisor)
graph.add_node("flight_agent", flight_agent)
graph.add_node("hotel_agent", hotel_agent)
graph.add_node("policy_agent", policy_agent)
graph.add_node("itinerary_agent", itinerary_agent)
graph.add_node("critic_agent", critic_agent)
graph.add_node("final_agent", final_agent)
graph.add_node("booking_agent", booking_agent)

# Workflow Creation / Define the flow of agents / nodes
# supervisor fans out to whichever specialist agent(s) it picked; LangGraph runs them in
# parallel and waits for all of them (fan-in) before itinerary_agent runs.
graph.add_edge(START, "supervisor")
graph.add_conditional_edges("supervisor", route_from_supervisor, ["flight_agent", "hotel_agent", "policy_agent", "itinerary_agent"])
graph.add_edge("flight_agent", "itinerary_agent")
graph.add_edge("hotel_agent", "itinerary_agent")
graph.add_edge("policy_agent", "itinerary_agent")
graph.add_edge("itinerary_agent", "critic_agent")
graph.add_conditional_edges("critic_agent", route_after_critic, ["itinerary_agent", "final_agent"])
graph.add_edge("final_agent", "booking_agent")
graph.add_edge("booking_agent", END)

#Memory Creation

_conn = psycopg.connect(DATABASE_URL , autocommit=True)
checkpointer =PostgresSaver(_conn)
checkpointer.setup()

#Grap Compiling
# interrupt_before pauses the run right before booking_agent executes — this is the
# human-in-the-loop gate: a real client-facing system would require explicit human
# approval here before anything irreversible (an actual paid booking) happens.

app = graph.compile(checkpointer=checkpointer, interrupt_before=["booking_agent"])

# running main function
if __name__ == "__main__":

    config={
        "configurable": {
            "thread_id": "user_ahsan"
        }
    }

    user_input = input("Enter your travel request: ")

    result = app.invoke({
        "messages": [HumanMessage(content=user_input)],
        "user_query": user_input,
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
    },
    config=config
    )

    print("\n Final Response")
    print(result['messages'][-1].content)

    print("\n Reasoning Trail")
    for note in result.get("scratchpad", []):
        print(f"  - {note}")

    # Human-in-the-loop: the graph paused right before booking_agent (interrupt_before).
    # Only resume — i.e. actually "finalize the booking" — if a human explicitly approves.
    pending = app.get_state(config).next
    if "booking_agent" in pending:
        approve = input("\nApprove booking and finalize? (y/n): ").strip().lower()
        if approve == "y":
            final_state = app.invoke(None, config=config)
            print("\n" + final_state["messages"][-1].content)
        else:
            print("\nBooking not confirmed — plan left pending, nothing was booked.")
