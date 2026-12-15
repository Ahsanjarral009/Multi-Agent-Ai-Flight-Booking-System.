export type AgentNodeId =
  | "supervisor"
  | "flight_agent"
  | "hotel_agent"
  | "policy_agent"
  | "itinerary_agent"
  | "critic_agent"
  | "final_agent"
  | "booking_agent";

export type StreamEvent = {
  node: string;
  update: Record<string, unknown>;
};

export type AgentStatus = "idle" | "running" | "done";

export type NodeRun = {
  node: AgentNodeId;
  status: AgentStatus;
  pass: number; // which loop iteration this run belongs to (critic can send itinerary_agent back)
};

export type PlanState = {
  flight_results: string;
  hotel_results: string;
  policy_notes: string;
  itinerary: string;
  critic_feedback: string;
  approved: boolean;
  revision_count: number;
  llm_calls: number;
  next_agents: string[];
  scratchpad: string[];
  final_message: string;
};

export const EMPTY_PLAN_STATE: PlanState = {
  flight_results: "",
  hotel_results: "",
  policy_notes: "",
  itinerary: "",
  critic_feedback: "",
  approved: false,
  revision_count: 0,
  llm_calls: 0,
  next_agents: [],
  scratchpad: [],
  final_message: "",
};
