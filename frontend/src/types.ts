export interface NLResponse {
  original_text: string;
  intent:
    | "ARM_SYSTEM"
    | "DISARM_SYSTEM"
    | "ADD_USER"
    | "REMOVE_USER"
    | "LIST_USERS"
    | "UNKNOWN";
  entities: Record<string, unknown>;
  api_call: string | null;
  api_response: Record<string, unknown>;
  correlation_id: string;
}
