export interface Source {
  n: number;
  id: string;
  title: string;
  publisher?: string | null;
  url?: string | null;
  category?: string | null;
  section?: string | null;
  page?: number | null;
  trust_level?: string | null;
  last_verified?: string | null;
}

export interface ChatMeta {
  in_scope: boolean;
  abstained: boolean;
  retrieval_ms: number;
  llm_ms: number;
  model: string;
  usage?: Record<string, unknown> | null;
  blocked?: string | null;
  citations?: {
    markers?: number[];
    cited?: number[];
    unused?: number[];
    dropped_markers?: number[];
    dropped_urls?: string[];
    citation_count?: number;
  } | null;
  truncated?: boolean;
  finish_reason?: string | null;
}

export interface ChatResponse {
  session_id: string;
  message_id: string;
  answer: string;
  sources: Source[];
  meta: ChatMeta;
}

export interface Health {
  status: "ok" | "degraded";
  provider: {
    ok: boolean;
    reachable: boolean;
    status_code: number | null;
    detail: string;
    model: string;
    model_present: boolean | null;
    models_count: number | null;
    latency_ms: number;
  };
  index: {
    ready: boolean;
    chunks: number;
    docs: number;
    ingested_at?: string | null;
    embedding_model?: string;
    reason?: string | null;
  };
  model: string;
  embedding_model: string;
  provider_configured: boolean;
  llm_mode?: string;
  zdr: boolean;
}

export interface PublicConfig {
  assistant_name: string;
  scope: string;
  suggested_questions: string[];
  disclaimer: string;
  retention_notice: string;
  max_message_chars: number;
  rate_limit_per_minute: number;
  model: string;
}

export type Role = "user" | "assistant";

export interface ChatMessage {
  id: string;
  serverId?: string;
  role: Role;
  content: string;
  sources?: Source[];
  meta?: ChatMeta;
  error?: string;
  pending?: boolean;
}

export type StreamEvent =
  | { type: "session"; session_id: string }
  | { type: "sources"; sources: Source[] }
  | { type: "token"; text: string }
  | { type: "done"; meta: ChatMeta; message_id?: string }
  | { type: "error"; code?: string; message: string };
