import type {
  Audit,
  Context,
  Evidence,
  QualifierItem,
  Task,
  Workspace,
} from "./types";

export function shortId(id: string): string {
  const parts = id.split("/");
  return parts[parts.length - 1] || id;
}

export type LifecycleTone =
  | "neutral"
  | "info"
  | "warning"
  | "success"
  | "destructive";

export interface RoleDescription {
  role: string;
  purpose: string;
  label: string;
  summary: string;
  canRead: string[];
  canWrite: string[];
  isReviewer: boolean;
}

const ROLE_META: Record<string, Omit<RoleDescription, "role">> = {
  triage: {
    purpose: "intake",
    label: "Intake & Triage",
    summary:
      "Reviews incoming patient reports and care schedules, and logs family or intake reports without altering active clinical instructions.",
    canRead: ["Patient reports", "Care schedules"],
    canWrite: ["Intake reports"],
    isReviewer: false,
  },
  monitoring: {
    purpose: "monitor",
    label: "Clinical Monitoring",
    summary:
      "Tracks patient observations and clinical safety conditions without access to care schedules or sensitive notes.",
    canRead: ["Observations", "Governing conditions"],
    canWrite: ["Observations", "Governing conditions"],
    isReviewer: false,
  },
  coordination: {
    purpose: "follow-up",
    label: "Care Coordination",
    summary:
      "Executes scheduled patient follow-ups against the current documented care instruction and its governing safety conditions.",
    canRead: ["Care schedules", "Governing conditions"],
    canWrite: [],
    isReviewer: false,
  },
  reviewer: {
    purpose: "review",
    label: "Compliance & Clinical Reviewer",
    summary:
      "Inspects the complete authorized record, resolves discrepancies, manages agent role grants, and audits memory governance decisions.",
    canRead: [
      "Care schedules",
      "Governing conditions",
      "Patient reports",
      "Observations",
      "Sensitive records",
    ],
    canWrite: [
      "Care instructions",
      "Reports",
      "Conditions",
      "Observations",
      "Governance decisions",
    ],
    isReviewer: true,
  },
};

export function describeRole(role: string, purpose?: string): RoleDescription {
  const meta = ROLE_META[role];
  if (meta) {
    return {
      role,
      ...meta,
      purpose: purpose || meta.purpose,
    };
  }
  return {
    role,
    purpose: purpose || "runtime",
    label: role ? role.charAt(0).toUpperCase() + role.slice(1) : "Agent",
    summary: `Scoped workspace identity operating under the ${purpose || "runtime"} purpose.`,
    canRead: [],
    canWrite: [],
    isReviewer: false,
  };
}

export type BitemporalClassification =
  | "current"
  | "historical"
  | "pre-correction"
  | "future";

export interface BitemporalWindowDescription {
  classification: BitemporalClassification;
  label: string;
  title: string;
  summary: string;
  asOf: number;
  effectiveBy: number;
  currentDay: number;
  exceedsClock: boolean;
  hasHindsightGap: boolean;
}

/**
 * Classify a bitemporal memory window.
 * @param asOf Knowledge cutoff day ("known by day", recorded <= asOf)
 * @param effectiveBy Clinical effective cutoff day ("effective day", effective <= effectiveBy)
 * @param currentDay Current simulation clock day
 */
export function describeBitemporalWindow(
  asOf: number,
  effectiveBy: number,
  currentDay: number,
): BitemporalWindowDescription {
  const exceedsClock = asOf > currentDay || effectiveBy > currentDay;
  if (exceedsClock) {
    return {
      classification: "future",
      label: "Exceeds clock",
      title: "Beyond simulation clock",
      summary: `Requested Day ${Math.max(asOf, effectiveBy)} is ahead of the current simulation clock (Day ${currentDay}); the policy boundary rejects future queries.`,
      asOf,
      effectiveBy,
      currentDay,
      exceedsClock: true,
      hasHindsightGap: false,
    };
  }

  if (asOf < currentDay) {
    const gapNote =
      effectiveBy > asOf
        ? `Clinical effective cutoff (Day ${effectiveBy}) extends past the knowledge cutoff (Day ${asOf}).`
        : `Backdated corrections recorded between Day ${asOf} and Day ${currentDay} are hidden.`;
    return {
      classification: "pre-correction",
      label: "Pre-correction belief",
      title: `Point-in-time belief (known as of Day ${asOf})`,
      summary: `Reconstructs what Care Ledger knew on Day ${asOf} for care effective by Day ${effectiveBy}. ${gapNote}`,
      asOf,
      effectiveBy,
      currentDay,
      exceedsClock: false,
      hasHindsightGap: true,
    };
  }

  if (effectiveBy < currentDay) {
    return {
      classification: "historical",
      label: "Historical snapshot",
      title: `Retrospective snapshot (effective Day ${effectiveBy})`,
      summary: `Shows what was clinically effective by Day ${effectiveBy}, incorporating all backdated corrections recorded through Day ${asOf}.`,
      asOf,
      effectiveBy,
      currentDay,
      exceedsClock: false,
      hasHindsightGap: false,
    };
  }

  return {
    classification: "current",
    label: "Current view",
    title: `Live clinical view (Day ${currentDay})`,
    summary: `Shows active instructions effective by Day ${effectiveBy} using all evidence recorded through Day ${asOf}.`,
    asOf,
    effectiveBy,
    currentDay,
    exceedsClock: false,
    hasHindsightGap: false,
  };
}

export interface IntegrityLink {
  instructionId: string;
  instructionLabel: string;
  targetId: string;
  targetLabel: string;
  kind: "governed_by" | "qualifier";
  relation?: QualifierItem["relation"];
  untilDay?: number;
  attached: boolean;
}

export interface PacketIntegrityReport {
  status: "intact" | "detached" | "empty";
  intact: boolean;
  totalLinks: number;
  attachedCount: number;
  detachedCount: number;
  attached: IntegrityLink[];
  detached: IntegrityLink[];
  links: IntegrityLink[];
  summary: string;
}

/**
 * Verify whether every `governed_by` rule and qualifier dependency referenced
 * by items in a context packet is actually present in `context.items`.
 */
export function describePacketIntegrity(
  context: Context,
): PacketIntegrityReport {
  if (!context.items.length) {
    return {
      status: "empty",
      intact: true,
      totalLinks: 0,
      attachedCount: 0,
      detachedCount: 0,
      attached: [],
      detached: [],
      links: [],
      summary: "No authorized records were returned in this context packet.",
    };
  }

  const returnedIds = new Set(context.items.map((item) => item.id));
  const links: IntegrityLink[] = [];

  for (const item of context.items) {
    if (item.governed_by) {
      links.push({
        instructionId: item.id,
        instructionLabel: shortId(item.id),
        targetId: item.governed_by,
        targetLabel: shortId(item.governed_by),
        kind: "governed_by",
        attached: returnedIds.has(item.governed_by),
      });
    }
    if (item.qualifiers?.length) {
      for (const qualifier of item.qualifiers) {
        links.push({
          instructionId: item.id,
          instructionLabel: shortId(item.id),
          targetId: qualifier.evidence,
          targetLabel: shortId(qualifier.evidence),
          kind: "qualifier",
          relation: qualifier.relation,
          untilDay: qualifier.until_day,
          attached: returnedIds.has(qualifier.evidence),
        });
      }
    }
  }

  const attached = links.filter((link) => link.attached);
  const detached = links.filter((link) => !link.attached);

  if (detached.length > 0) {
    const missingNames = Array.from(
      new Set(detached.map((link) => link.targetLabel)),
    ).join(", ");
    return {
      status: "detached",
      intact: false,
      totalLinks: links.length,
      attachedCount: attached.length,
      detachedCount: detached.length,
      attached,
      detached,
      links,
      summary: `Safety hazard: ${detached.length} governing reference${detached.length === 1 ? "" : "s"} (${missingNames}) ${detached.length === 1 ? "is" : "are"} missing from this packet.`,
    };
  }

  return {
    status: "intact",
    intact: true,
    totalLinks: links.length,
    attachedCount: attached.length,
    detachedCount: 0,
    attached,
    detached: [],
    links,
    summary:
      links.length > 0
        ? `All ${links.length} governing rule and qualifier reference${links.length === 1 ? " is" : "s are"} attached in this packet.`
        : "Packet items carry no external governing rule dependencies.",
  };
}

export interface TaskLifecycleStageInfo {
  state: string;
  stepIndex: number;
  stage:
    | "queued"
    | "evaluating"
    | "blocked"
    | "completed"
    | "cancelled"
    | "unknown";
  label: string;
  description: string;
  terminal: boolean;
  tone: LifecycleTone;
}

export function taskLifecycleStage(state: string): TaskLifecycleStageInfo {
  switch (state) {
    case "pending":
      return {
        state,
        stepIndex: 0,
        stage: "queued",
        label: "Pending",
        description: "Scheduled and waiting for due-day worker evaluation.",
        terminal: false,
        tone: "info",
      };
    case "leased":
      return {
        state,
        stepIndex: 1,
        stage: "evaluating",
        label: "Leased",
        description:
          "Claimed by worker; independently checking all four safety gates.",
        terminal: false,
        tone: "info",
      };
    case "waiting":
      return {
        state,
        stepIndex: 2,
        stage: "blocked",
        label: "Waiting",
        description:
          "Held at safety gate check until the blocking condition or conflict clears.",
        terminal: false,
        tone: "warning",
      };
    case "completed":
      return {
        state,
        stepIndex: 3,
        stage: "completed",
        label: "Completed",
        description:
          "All four gates verified; follow-up outbox action committed.",
        terminal: true,
        tone: "success",
      };
    case "cancelled":
      return {
        state,
        stepIndex: 3,
        stage: "cancelled",
        label: "Cancelled",
        description:
          "Closed without execution because a newer instruction superseded this version.",
        terminal: true,
        tone: "destructive",
      };
    default:
      return {
        state,
        stepIndex: 0,
        stage: "unknown",
        label: state || "Unknown",
        description: `Current task status: ${state || "unknown"}.`,
        terminal: false,
        tone: "neutral",
      };
  }
}

export interface TranslatedReason {
  code: string;
  label: string;
  explanation: string;
}

const REASON_CATALOG: Record<string, TranslatedReason> = {
  no_active_grant: {
    code: "no_active_grant",
    label: "Authorization withdrawn",
    explanation:
      "The care coordination agent's access grant is currently revoked; follow-ups stay on hold until restored.",
  },
  "authorization withdrawn": {
    code: "no_active_grant",
    label: "Authorization withdrawn",
    explanation:
      "The care coordination agent's access grant is currently revoked; follow-ups stay on hold until restored.",
  },
  superseded: {
    code: "superseded",
    label: "Instruction superseded",
    explanation:
      "A newer care instruction replaced this version, so the stale follow-up was cancelled.",
  },
  "instruction superseded": {
    code: "superseded",
    label: "Instruction superseded",
    explanation:
      "A newer care instruction replaced this version, so the stale follow-up was cancelled.",
  },
  blocked_by_governing_condition: {
    code: "blocked_by_governing_condition",
    label: "Governing rule blocks execution",
    explanation:
      "A required governing condition blocks execution or is restricted pending specialist review.",
  },
  "governing evidence requires review": {
    code: "blocked_by_governing_condition",
    label: "Governing rule requires review",
    explanation:
      "A blocking clinical condition or unavailable governing rule prevents execution until cleared.",
  },
  open_conflict: {
    code: "open_conflict",
    label: "Open discrepancy",
    explanation:
      "An unconfirmed report or disputed proposal conflicts with the active instruction and requires reviewer confirmation.",
  },
  "unresolved discrepancy": {
    code: "open_conflict",
    label: "Unresolved discrepancy",
    explanation:
      "An unconfirmed report or disputed proposal conflicts with the active instruction and requires reviewer confirmation.",
  },
  due_not_reached: {
    code: "due_not_reached",
    label: "Due day not reached",
    explanation:
      "Waiting for the simulation clock to reach the scheduled follow-up due day.",
  },
  scheduled: {
    code: "scheduled",
    label: "Scheduled for follow-up",
    explanation:
      "Queued for execution once its due day arrives and all safety gates pass.",
  },
  "current instruction and authorization verified": {
    code: "verified",
    label: "Verified and executed",
    explanation:
      "Active grant, current instruction, governing rules, and discrepancy checks all passed.",
  },
  verified: {
    code: "verified",
    label: "Verified and executed",
    explanation:
      "Active grant, current instruction, governing rules, and discrepancy checks all passed.",
  },
  "leased for execution": {
    code: "leased",
    label: "Leased for verification",
    explanation: "Worker is actively evaluating safety gates.",
  },
};

export function humanizeTaskReason(reason: string): TranslatedReason {
  const normalized = reason.trim().toLowerCase();
  const hit = REASON_CATALOG[normalized];
  if (hit) return hit;
  return {
    code: normalized || "unknown",
    label: reason || "Pending check",
    explanation: reason || "Awaiting worker safety verification.",
  };
}

export type GateStatus = "passed" | "blocked" | "pending";

export interface TaskGate {
  key: "grant" | "version" | "rules" | "discrepancies";
  label:
    | "Access Grant"
    | "Current Version"
    | "Governing Rules"
    | "Discrepancies";
  status: GateStatus;
  detail: string;
}

export interface TaskGatesSummary {
  taskId: string;
  triggerId: string;
  stage: TaskLifecycleStageInfo;
  dueReached: boolean;
  dueDetail: string;
  reasonCode: string;
  reasonText: string;
  allClear: boolean;
  gates: [TaskGate, TaskGate, TaskGate, TaskGate];
}

function hasActiveExceptionText(
  conditionText: string | undefined,
  currentDay: number,
): boolean {
  if (!conditionText) return false;
  const match = conditionText.match(/through day (\d+)/i);
  if (!match) return false;
  const untilDay = Number(match[1]);
  return Number.isFinite(untilDay) && currentDay <= untilDay;
}

/**
 * Evaluate the 4 execution gates (`Access Grant`, `Current Version`,
 * `Governing Rules`, `Discrepancies`) for a follow-up task against workspace state.
 */
export function describeTaskGates(
  task: Task,
  workspace: Workspace,
): TaskGatesSummary {
  const triggerId = task.trigger_id ?? task.id;
  const stage = taskLifecycleStage(task.state);
  const dueReached = workspace.day >= task.due;
  const dueDetail = dueReached
    ? `Due Day ${task.due} reached (clock at Day ${workspace.day})`
    : `Due Day ${task.due} (${task.due - workspace.day} day${task.due - workspace.day === 1 ? "" : "s"} remaining)`;

  const reasonNormalized = task.reason.trim().toLowerCase();
  const translated =
    task.state === "pending" && !dueReached && reasonNormalized === "scheduled"
      ? REASON_CATALOG.due_not_reached
      : humanizeTaskReason(task.reason);

  const instruction = workspace.timeline.find((item) => item.id === triggerId);
  const guardItem = instruction?.guard
    ? workspace.timeline.find((item) => item.id === instruction.guard)
    : undefined;

  // Gate 1: Access Grant (coordination role must be enabled)
  const coordGrant = workspace.grants.find((g) => g.role === "coordination");
  let grantGate: TaskGate;
  if (
    reasonNormalized === "authorization withdrawn" ||
    reasonNormalized === "no_active_grant" ||
    (coordGrant && !coordGrant.enabled)
  ) {
    grantGate = {
      key: "grant",
      label: "Access Grant",
      status: "blocked",
      detail: coordGrant
        ? `Coordination grant v${coordGrant.version} is revoked.`
        : "Coordination authorization was withdrawn.",
    };
  } else if (coordGrant) {
    grantGate = {
      key: "grant",
      label: "Access Grant",
      status: "passed",
      detail: `Coordination grant v${coordGrant.version} is active.`,
    };
  } else if (workspace.role === "coordination") {
    grantGate = {
      key: "grant",
      label: "Access Grant",
      status: "passed",
      detail: "Active coordination grant verified for this session.",
    };
  } else {
    grantGate = {
      key: "grant",
      label: "Access Grant",
      status: task.state === "completed" ? "passed" : "pending",
      detail: "Grant state verified by reviewer or worker at execution.",
    };
  }

  // Gate 2: Current Version
  let versionGate: TaskGate;
  if (
    task.state === "cancelled" ||
    reasonNormalized === "instruction superseded" ||
    reasonNormalized === "superseded" ||
    instruction?.current === false
  ) {
    versionGate = {
      key: "version",
      label: "Current Version",
      status: "blocked",
      detail: `Instruction ${shortId(triggerId)} has been superseded by a newer revision.`,
    };
  } else if (instruction?.current || task.state === "completed") {
    versionGate = {
      key: "version",
      label: "Current Version",
      status: "passed",
      detail: `Instruction ${shortId(triggerId)} is the current active version.`,
    };
  } else {
    versionGate = {
      key: "version",
      label: "Current Version",
      status: "pending",
      detail: `Awaiting confirmation of active head for ${shortId(triggerId)}.`,
    };
  }

  // Gate 3: Governing Rules
  const exceptionActive =
    hasActiveExceptionText(instruction?.condition, workspace.day) ||
    Boolean(
      instruction?.qualifiers?.some(
        (q) =>
          q.relation === "temporary-exception" && workspace.day <= q.until_day,
      ),
    );
  const blockedByReason =
    reasonNormalized === "governing evidence requires review" ||
    reasonNormalized === "blocked_by_governing_condition";
  const blockedByGuard = Boolean(guardItem?.blocks_execution) && !exceptionActive;

  let rulesGate: TaskGate;
  if (blockedByReason || (blockedByGuard && task.state !== "completed")) {
    const ruleText =
      guardItem?.body ||
      instruction?.condition ||
      "Governing safety condition blocks execution.";
    rulesGate = {
      key: "rules",
      label: "Governing Rules",
      status: "blocked",
      detail: ruleText,
    };
  } else if (exceptionActive) {
    rulesGate = {
      key: "rules",
      label: "Governing Rules",
      status: "passed",
      detail:
        instruction?.condition ||
        "Temporary clinical exception is active through the due window.",
    };
  } else if (guardItem || instruction?.condition) {
    rulesGate = {
      key: "rules",
      label: "Governing Rules",
      status: "passed",
      detail:
        guardItem?.body ||
        instruction?.condition ||
        "Governing clinical condition cleared.",
    };
  } else {
    rulesGate = {
      key: "rules",
      label: "Governing Rules",
      status: "passed",
      detail: "No blocking governing conditions attached.",
    };
  }

  // Gate 4: Discrepancies
  const openConflicts = workspace.conflicts.filter(
    (conflict) =>
      conflict.state === "open" && conflict.current === triggerId,
  );
  const resolvedConflicts = workspace.conflicts.filter(
    (conflict) =>
      conflict.state === "resolved" && conflict.current === triggerId,
  );

  let discrepanciesGate: TaskGate;
  if (
    openConflicts.length > 0 ||
    reasonNormalized === "unresolved discrepancy" ||
    reasonNormalized === "open_conflict"
  ) {
    discrepanciesGate = {
      key: "discrepancies",
      label: "Discrepancies",
      status: "blocked",
      detail:
        openConflicts.length > 0
          ? `${openConflicts.length} open discrepancy against ${shortId(triggerId)} requires reviewer confirmation.`
          : "An open discrepancy against this instruction blocks execution.",
    };
  } else if (resolvedConflicts.length > 0) {
    discrepanciesGate = {
      key: "discrepancies",
      label: "Discrepancies",
      status: "passed",
      detail: "Reported discrepancy resolved; documented version confirmed.",
    };
  } else {
    discrepanciesGate = {
      key: "discrepancies",
      label: "Discrepancies",
      status: "passed",
      detail: "No open discrepancies against this instruction.",
    };
  }

  const gates: [TaskGate, TaskGate, TaskGate, TaskGate] = [
    grantGate,
    versionGate,
    rulesGate,
    discrepanciesGate,
  ];

  return {
    taskId: task.id,
    triggerId,
    stage,
    dueReached,
    dueDetail,
    reasonCode: translated.code,
    reasonText: translated.explanation,
    allClear: gates.every((gate) => gate.status === "passed"),
    gates,
  };
}

export type AuditCategory =
  | "access"
  | "query"
  | "governance"
  | "execution"
  | "retention"
  | "ingestion"
  | "denial";

export interface HumanizedAudit {
  id: string;
  day: number;
  actor: string;
  purpose: string;
  operation: string;
  category: AuditCategory;
  operationLabel: string;
  tone: LifecycleTone;
  sentence: string;
  refs: string[];
  shortRefs: string[];
  policy: string;
  at?: string;
  denied: boolean;
}

function parseRefs(raw: string): string[] {
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      return parsed.map((entry) => String(entry));
    }
  } catch {
    // Fall back to raw string when refs is non-JSON text
  }
  return [raw];
}

export function humanizeAuditEntry(audit: Audit): HumanizedAudit {
  const refs = parseRefs(audit.refs);
  const shortRefs = refs.map(shortId);
  const refList = shortRefs.join(", ");
  const denied = audit.reason.trim().toLowerCase() === "denied or invalid request";

  if (denied) {
    return {
      id: audit.id,
      day: audit.day,
      actor: audit.actor,
      purpose: audit.purpose,
      operation: audit.operation,
      category: "denial",
      operationLabel: "Denied",
      tone: "destructive",
      sentence: `Denied ${audit.actor} (${audit.purpose}) request for "${audit.operation}" on Day ${audit.day} under policy ${audit.policy}.`,
      refs,
      shortRefs,
      policy: audit.policy,
      at: audit.at,
      denied: true,
    };
  }

  const op = audit.operation;
  let category: AuditCategory = "governance";
  let operationLabel = op;
  let tone: LifecycleTone = "neutral";
  let sentence = `${audit.actor} performed ${op} (${audit.reason}).`;

  if (op === "workspace") {
    category = "access";
    operationLabel = "Workspace read";
    tone = "info";
    sentence = `${audit.actor} (${audit.purpose}) loaded a purpose-scoped workspace snapshot with ${shortRefs.length} authorized record${shortRefs.length === 1 ? "" : "s"}.`;
  } else if (op.startsWith("context/")) {
    const method = op.slice("context/".length);
    category = "query";
    operationLabel = method === "bm25" ? "BM25 replay" : "Governed query";
    tone = method === "bm25" ? "warning" : "info";
    sentence = `${audit.actor} assembled a ${method} memory packet (${shortRefs.length} item${shortRefs.length === 1 ? "" : "s"}) — ${audit.reason}.`;
  } else if (op === "compare") {
    category = "query";
    operationLabel = "Comparison replay";
    tone = "info";
    sentence = `Reviewer ran a side-by-side BM25 vs. governed memory replay using the coordination scope.`;
  } else if (op === "audit") {
    category = "access";
    operationLabel = "Audit inspection";
    tone = "neutral";
    sentence = `Reviewer inspected the compliance decision log on Day ${audit.day}.`;
  } else if (op === "ingest") {
    category = "ingestion";
    operationLabel = `Ingest (${audit.reason})`;
    tone = audit.reason === "proposal" ? "warning" : "success";
    sentence =
      audit.reason === "duplicate"
        ? `${audit.actor} re-submitted duplicate evidence ${refList || "record"} (idempotent receipt).`
        : `${audit.actor} recorded ${audit.reason} ${refList || "record"} on Day ${audit.day}.`;
  } else if (op === "clock") {
    category = "governance";
    operationLabel = "Clock advance";
    tone = "info";
    sentence = `Reviewer advanced the simulation clock to Day ${audit.day}.`;
  } else if (op === "grant") {
    const enabled = audit.reason.toLowerCase() === "enabled";
    category = "governance";
    operationLabel = enabled ? "Grant restored" : "Grant revoked";
    tone = enabled ? "success" : "warning";
    sentence = `Reviewer ${enabled ? "restored" : "revoked"} access grant for ${refList || "agent"} (${audit.policy}).`;
  } else if (op === "restrict" || op === "restrict category") {
    category = "retention";
    operationLabel = "Access restricted";
    tone = "warning";
    sentence = `Reviewer withdrew role access to ${refList || "selected records"} while preserving the audit receipt.`;
  } else if (op === "delete" || op === "delete category") {
    category = "retention";
    operationLabel = "Evidence erased";
    tone = "destructive";
    sentence =
      audit.actor === "runtime"
        ? `Retention expiry automatically erased stored text for ${refList || "expired evidence"}.`
        : `Reviewer erased stored text and dependent quotations for ${refList || "selected evidence"}.`;
  } else if (op === "resolve") {
    category = "governance";
    operationLabel = "Discrepancy resolved";
    tone = "success";
    sentence = `Reviewer confirmed the documented version for ${refList || "discrepancy"} and requeued waiting tasks.`;
  } else if (op === "preview") {
    category = "access";
    operationLabel = "Role preview";
    tone = "info";
    sentence = `Reviewer issued a scoped demo preview credential for ${refList || "agent role"}.`;
  } else if (op === "claim") {
    category = "execution";
    operationLabel = "Task claimed";
    tone = "info";
    sentence = `Background worker leased follow-up task ${refList || ""} for due-day verification.`;
  } else if (op === "execute") {
    const translated = humanizeTaskReason(audit.reason);
    const completed = translated.code === "verified";
    const cancelled = translated.code === "superseded";
    category = "execution";
    operationLabel = completed
      ? "Task completed"
      : cancelled
        ? "Task cancelled"
        : "Task held";
    tone = completed ? "success" : cancelled ? "destructive" : "warning";
    sentence = `Coordination worker evaluated ${refList || "follow-up"}: ${translated.label} — ${translated.explanation}`;
  }

  return {
    id: audit.id,
    day: audit.day,
    actor: audit.actor,
    purpose: audit.purpose,
    operation: audit.operation,
    category,
    operationLabel,
    tone,
    sentence,
    refs,
    shortRefs,
    policy: audit.policy,
    at: audit.at,
    denied: false,
  };
}

export type GuardStatus = "blocking" | "exception" | "cleared" | "none";

export interface RevisionGuardInfo {
  id: string;
  shortId: string;
  label: string;
  status: GuardStatus;
  statusLabel: "Blocking" | "Exception" | "Cleared" | "Unguarded";
  body: string;
  blocksExecution: boolean;
  actor?: string;
  effective?: number;
}

export interface RevisionNode {
  id: string;
  shortId: string;
  body: string;
  actor: string;
  effective: number;
  recorded: number;
  target: string;
  current: boolean;
  statusLabel: "Current" | "Superseded";
  guard?: RevisionGuardInfo;
  evidence: Evidence;
}

export interface RevisionChain {
  rootId: string;
  currentId: string;
  nodes: RevisionNode[];
  activeGuard?: RevisionGuardInfo;
  proposals: Evidence[];
  reports: Evidence[];
}

function resolveGuardInfo(
  instruction: Evidence,
  byId: Map<string, Evidence>,
): RevisionGuardInfo | undefined {
  const guardId = instruction.guard || instruction.governed_by || "";
  const guardEv = guardId ? byId.get(guardId) : undefined;
  const conditionText = instruction.condition?.trim() || guardEv?.body || "";

  if (!guardId && !conditionText) {
    return undefined;
  }

  const hasTempException =
    Boolean(
      instruction.qualifiers?.some(
        (q) => q.relation === "temporary-exception",
      ),
    ) || /through day \d+/i.test(conditionText);

  const blocks = Boolean(guardEv?.blocks_execution);
  let status: GuardStatus = "cleared";
  let statusLabel: RevisionGuardInfo["statusLabel"] = "Cleared";

  if (hasTempException) {
    status = "exception";
    statusLabel = "Exception";
  } else if (blocks) {
    status = "blocking";
    statusLabel = "Blocking";
  }

  return {
    id: guardId || `${instruction.id}#condition`,
    shortId: guardId ? shortId(guardId) : "condition",
    label: conditionText || shortId(guardId),
    status,
    statusLabel,
    body: conditionText,
    blocksExecution: blocks && !hasTempException,
    actor: guardEv?.actor,
    effective: guardEv?.effective,
  };
}

/**
 * Build chronological instruction revision chains (`initial -> amended -> ...`)
 * along with governing condition constraints (`Blocking` / `Exception` / `Cleared`)
 * and linked proposals/reports for visual lineage rendering.
 */
export function buildRevisionChains(timeline: Evidence[]): RevisionChain[] {
  const byId = new Map<string, Evidence>(
    timeline.map((item) => [item.id, item]),
  );
  const instructions = timeline.filter((item) => item.kind === "instruction");
  if (!instructions.length) {
    return [];
  }

  const instructionIds = new Set(instructions.map((item) => item.id));
  const childrenByTarget = new Map<string, Evidence[]>();

  for (const inst of instructions) {
    if (inst.target && instructionIds.has(inst.target)) {
      const list = childrenByTarget.get(inst.target) ?? [];
      list.push(inst);
      childrenByTarget.set(inst.target, list);
    }
  }

  for (const list of childrenByTarget.values()) {
    list.sort((a, b) => a.effective - b.effective || a.recorded - b.recorded);
  }

  const roots = instructions
    .filter((inst) => !inst.target || !instructionIds.has(inst.target))
    .sort((a, b) => a.effective - b.effective || a.recorded - b.recorded);

  const visited = new Set<string>();
  const chains: RevisionChain[] = [];

  const toNode = (inst: Evidence): RevisionNode => ({
    id: inst.id,
    shortId: shortId(inst.id),
    body: inst.body,
    actor: inst.actor,
    effective: inst.effective,
    recorded: inst.recorded,
    target: inst.target ?? "",
    current: Boolean(inst.current),
    statusLabel: inst.current ? "Current" : "Superseded",
    guard: resolveGuardInfo(inst, byId),
    evidence: inst,
  });

  const walkChain = (root: Evidence) => {
    const chainInstructions: Evidence[] = [];
    const queue: Evidence[] = [root];

    while (queue.length > 0) {
      const current = queue.shift()!;
      if (visited.has(current.id)) continue;
      visited.add(current.id);
      chainInstructions.push(current);
      const next = childrenByTarget.get(current.id);
      if (next?.length) {
        queue.push(...next);
      }
    }

    const nodes = chainInstructions.map(toNode);
    const nodeIds = new Set(nodes.map((n) => n.id));
    const headNode =
      nodes.find((n) => n.current) ?? nodes[nodes.length - 1];

    const proposals = timeline.filter(
      (item) =>
        item.kind === "proposal" && item.target && nodeIds.has(item.target),
    );
    const reports = timeline.filter(
      (item) =>
        item.kind === "report" && item.target && nodeIds.has(item.target),
    );

    chains.push({
      rootId: nodes[0].id,
      currentId: headNode.id,
      nodes,
      activeGuard: headNode.guard,
      proposals,
      reports,
    });
  };

  for (const root of roots) {
    walkChain(root);
  }

  // Fallback for any disconnected cycle in malformed data
  for (const inst of instructions) {
    if (!visited.has(inst.id)) {
      walkChain(inst);
    }
  }

  return chains;
}
