export type RoleName = "triage" | "monitoring" | "coordination" | "reviewer";

export type PurposeName = "intake" | "monitor" | "follow-up" | "review";

export type EvidenceKind =
  | "instruction"
  | "condition"
  | "report"
  | "observation"
  | "proposal";

export type EvidenceCategory =
  | "schedule"
  | "condition"
  | "report"
  | "observation"
  | "sensitive";

export type QualifierRelation = "requires" | "temporary-exception";

export interface QualifierItem {
  relation: QualifierRelation;
  evidence: string;
  until_day: number;
}

export interface Evidence {
  id: string;
  kind: EvidenceKind;
  body: string;
  effective: number;
  recorded: number;
  actor: string;
  blocks_execution?: boolean;
  guard?: string;
  condition?: string;
  target?: string;
  current?: boolean;
  governed_by?: string;
  supersedes?: string;
  qualifiers?: QualifierItem[];
}

export interface ContextItem extends Evidence {
  governed_by?: string;
  supersedes?: string;
  qualifiers?: QualifierItem[];
}

export type ContextStatus = "available" | "insufficient";

export interface Context {
  items: ContextItem[];
  tokens: number;
  status: ContextStatus;
  decision: string;
}

export interface CompareResult {
  bm25: Context;
  governed: Context;
}

export interface Delivery {
  role: RoleName;
  delivered: string;
  current: string;
  decision: string;
  day: number;
  stale: boolean;
}

export type TaskState =
  | "pending"
  | "leased"
  | "completed"
  | "cancelled"
  | "waiting";

export interface Task {
  id: string;
  due: number;
  state: TaskState;
  reason: string;
  attempts: number;
  patient?: string;
  trigger_id?: string;
  lease?: number;
}

export type ConflictState = "open" | "resolved";

export interface Conflict {
  id: string;
  reported: string;
  current: string;
  state: ConflictState;
  patient?: string;
}

export interface Grant {
  role: RoleName;
  enabled: boolean;
  version: number;
  categories: EvidenceCategory[];
  id?: string;
  patient?: string;
}

export interface Audit {
  id: string;
  actor: string;
  purpose: string;
  operation: string;
  reason: string;
  refs: string;
  day: number;
  policy: string;
  patient?: string;
  at?: string;
}

export interface Workspace {
  day: number;
  role: RoleName;
  purpose: PurposeName | string;
  decision?: string;
  timeline: Evidence[];
  tasks: Task[];
  conflicts: Conflict[];
  grants: Grant[];
  deliveries: Delivery[];
}

export type PageName = "Timeline" | "Work queue" | "Reviewer" | "Comparison";

export interface QueryDraft {
  text: string;
  effective: number;
  known: number;
  budget: number;
  mode?: "topic" | "current";
}

export interface ActionReceipt {
  decision: string;
  affected?: number;
  event?: string;
}

export interface PreviewResponse {
  token: string;
  decision: string;
}

export type ApiChannel = "workspace" | "query" | "audit" | "action";
