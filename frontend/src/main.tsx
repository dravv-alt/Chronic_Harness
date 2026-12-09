import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import { createRoot } from "react-dom/client";
import {
  AlertCircle,
  CalendarRange,
  CheckCircle2,
  GitCompareArrows,
  KeyRound,
  ListTodo,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import "./style.css";
import {
  patientApiPath,
  RequestCoordinator,
  apiRequest,
  type ApiChannel,
} from "@/api";
import { describeRole } from "@/humanize";
import { cn } from "@/lib/utils";
import type {
  ActionReceipt,
  Audit,
  CompareResult,
  Context,
  PageName,
  PreviewResponse,
  QueryDraft,
  RoleName,
  Workspace,
} from "@/types";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { TimelineView } from "@/components/TimelineView";

const ComparisonView = lazy(() => import("@/components/ComparisonView"));
const WorkQueueView = lazy(() => import("@/components/WorkQueueView"));
const ReviewerView = lazy(() => import("@/components/ReviewerView"));

const PAGES: readonly PageName[] = [
  "Timeline",
  "Work queue",
  "Reviewer",
  "Comparison",
];

const PREVIEW_ROLES: readonly RoleName[] = [
  "reviewer",
  "triage",
  "monitoring",
  "coordination",
];

const PAGE_TITLES: Record<PageName, string> = {
  Timeline: "Patient timeline",
  "Work queue": "Follow-up queue",
  Reviewer: "Access & decisions",
  Comparison: "Memory comparison",
};

const PAGE_ICONS: Record<PageName, typeof CalendarRange> = {
  Timeline: CalendarRange,
  "Work queue": ListTodo,
  Reviewer: ShieldCheck,
  Comparison: GitCompareArrows,
};

const DEFAULT_QUERY_TEXT = "Revised check-in schedule six-week interval";

function ViewLoadingFallback() {
  return (
    <Card>
      <CardContent className="p-8 text-sm text-muted-foreground">
        Loading clinical workspace module…
      </CardContent>
    </Card>
  );
}

function App() {
  const coordinator = useMemo(() => new RequestCoordinator(), []);

  const [patient, setPatient] = useState("case-007");
  const [key, setKey] = useState("");
  const [preview, setPreview] = useState("");
  const [workspace, setWorkspace] = useState<Workspace>();
  const [page, setPage] = useState<PageName>("Timeline");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [queryDraft, setQueryDraft] = useState<QueryDraft>({
    text: DEFAULT_QUERY_TEXT,
    effective: 89,
    known: 89,
    budget: 256,
  });
  const [lastQueryBudget, setLastQueryBudget] = useState(256);
  const [result, setResult] = useState<Context>();
  const [comparison, setComparison] = useState<CompareResult>();

  const [auditLog, setAuditLog] = useState<Audit[]>([]);
  const [auditDecisionFilter, setAuditDecisionFilter] = useState("");
  const [nextDay, setNextDay] = useState(96);
  const [pendingCount, setPendingCount] = useState(0);

  const working = pendingCount > 0;
  const activeCredential = preview || key;
  const isReviewer = workspace?.role === "reviewer";

  useEffect(() => {
    return () => {
      coordinator.abortAll();
    };
  }, [coordinator]);

  const runChannel = useCallback(
    async <T,>(
      channel: ApiChannel,
      task: (signal: AbortSignal, isCurrent: () => boolean) => Promise<T>,
      options?: { clearMessages?: boolean },
    ): Promise<T | undefined> => {
      const clearMessages = options?.clearMessages ?? true;
      setPendingCount((c) => c + 1);
      if (clearMessages) {
        setError("");
        setNotice("");
      }
      try {
        const res = await coordinator.runChecked(channel, task);
        if (res.status === "aborted") {
          return undefined;
        }
        return res.data;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Request failed");
        return undefined;
      } finally {
        setPendingCount((c) => Math.max(0, c - 1));
      }
    },
    [coordinator],
  );

  const clearViews = useCallback(() => {
    setAuditLog([]);
    setResult(undefined);
    setComparison(undefined);
    setAuditDecisionFilter("");
  }, []);

  const fetchWorkspace = useCallback(
    async (credential = activeCredential, clearMessages = true) => {
      const data = await runChannel(
        "workspace",
        (signal) =>
          apiRequest<Workspace>(
            patientApiPath(patient, "workspace"),
            credential,
            "GET",
            undefined,
            signal,
          ),
        { clearMessages },
      );
      if (data) {
        setWorkspace(data);
      }
      return data;
    },
    [activeCredential, patient, runChannel],
  );

  const fetchAudit = useCallback(
    async (decisionId = "", clearMessages = false) => {
      const querySuffix = decisionId
        ? `audit?decision=${encodeURIComponent(decisionId)}`
        : "audit";
      const rows = await runChannel(
        "audit",
        (signal) =>
          apiRequest<Audit[]>(
            patientApiPath(patient, querySuffix),
            activeCredential,
            "GET",
            undefined,
            signal,
          ),
        { clearMessages },
      );
      if (rows) {
        setAuditLog(rows);
      }
      return rows;
    },
    [activeCredential, patient, runChannel],
  );

  async function handleConnect(e: FormEvent) {
    e.preventDefault();
    const data = await fetchWorkspace(activeCredential, true);
    if (data) {
      setQueryDraft((prev) => ({
        ...prev,
        effective: data.day,
        known: data.day,
      }));
      setNextDay(data.day + 7);
    }
  }

  async function handleAction(endpoint: string, body: unknown = {}) {
    const receipt = await runChannel("action", (signal) =>
      apiRequest<ActionReceipt>(
        patientApiPath(patient, endpoint),
        activeCredential,
        "POST",
        body,
        signal,
      ),
    );
    if (!receipt) return;
    clearViews();
    const refreshed = await fetchWorkspace(activeCredential, false);
    if (refreshed) {
      setNextDay((prev) => Math.max(prev, refreshed.day));
    }
    setNotice(`Recorded decision ${receipt.decision}`);
    if (refreshed && page === "Reviewer" && refreshed.role === "reviewer") {
      void fetchAudit("", false);
    }
  }

  async function handleQuery(draft: QueryDraft) {
    setQueryDraft(draft);
    setLastQueryBudget(draft.budget);
    const payload = {
      text: draft.text,
      effective: draft.effective,
      known: draft.known,
      budget: draft.budget,
    };
    const data = await runChannel("query", (signal) =>
      apiRequest<Context>(
        patientApiPath(patient, "context"),
        activeCredential,
        "POST",
        payload,
        signal,
      ),
    );
    if (data) {
      setResult(data);
    }
  }

  async function handleCompare(draft: QueryDraft) {
    setQueryDraft(draft);
    setLastQueryBudget(draft.budget);
    const payload = {
      text: draft.text,
      effective: draft.effective,
      known: draft.known,
      budget: draft.budget,
    };
    const data = await runChannel("query", (signal) =>
      apiRequest<CompareResult>(
        patientApiPath(patient, "compare"),
        activeCredential,
        "POST",
        payload,
        signal,
      ),
    );
    if (data) {
      setComparison(data);
    }
  }

  async function handleRolePreview(role: string) {
    coordinator.abort("query");
    coordinator.abort("audit");
    const scopedToken =
      role === "reviewer"
        ? ""
        : await runChannel("action", async (signal) => {
            const res = await apiRequest<PreviewResponse>(
              patientApiPath(patient, `preview/${role}`),
              key,
              "POST",
              {},
              signal,
            );
            return res.token;
          });
    if (role !== "reviewer" && scopedToken === undefined) {
      return;
    }
    const nextCred = scopedToken || key;
    const data = await runChannel(
      "workspace",
      (signal) =>
        apiRequest<Workspace>(
          patientApiPath(patient, "workspace"),
          nextCred,
          "GET",
          undefined,
          signal,
        ),
      { clearMessages: false },
    );
    if (data) {
      clearViews();
      setPreview(scopedToken || "");
      setWorkspace(data);
      setPage("Timeline");
    }
  }

  function handleCloseWorkspace() {
    coordinator.abortAll();
    setWorkspace(undefined);
    setKey("");
    setPreview("");
    setPage("Timeline");
    setError("");
    setNotice("");
    clearViews();
  }

  useEffect(() => {
    if (page === "Reviewer" && workspace?.role === "reviewer") {
      void fetchAudit("", false);
    }
  }, [page, workspace?.role, fetchAudit]);

  const roleDesc = workspace
    ? describeRole(workspace.role, workspace.purpose)
    : undefined;

  const visiblePages = PAGES.filter(
    (p) => isReviewer || (p !== "Reviewer" && p !== "Comparison"),
  );

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="flex h-[65px] items-center gap-3 bg-[#153e34] px-[4%] text-white shadow-xs">
        <b className="mark rounded">CL</b>
        <b className="text-base font-semibold tracking-tight">Care Ledger</b>
        <span className="ml-auto text-xs text-[#d3e2d9]">
          Synthetic care coordination
        </span>
      </header>

      {!workspace ? (
        <main className="mx-auto w-full max-w-[1070px] px-4 py-10 sm:px-8">
          <form className="login shadow-sm" onSubmit={handleConnect}>
            <div className="eyebrow">Local research workspace</div>
            <h1 className="font-serif text-3xl font-normal text-foreground">
              Care Ledger
            </h1>
            <p className="text-sm text-muted-foreground">
              Open a synthetic trajectory with its patient-scoped access key.
            </p>

            <label className="space-y-1.5 text-sm font-medium text-foreground">
              Patient ID
              <Input
                value={patient}
                onChange={(e) => setPatient(e.target.value)}
                required
              />
            </label>

            <label className="space-y-1.5 text-sm font-medium text-foreground">
              Access key
              <Input
                type="password"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                required
                autoComplete="off"
              />
            </label>

            <Button type="submit" disabled={working} className="w-full">
              <KeyRound className="size-4" aria-hidden="true" />
              Open workspace
            </Button>

            <small className="text-xs text-muted-foreground">
              Retrieve a local key with{" "}
              <code className="rounded bg-secondary px-1.5 py-0.5 font-mono text-[11px]">
                python -m harness key
              </code>
              .
            </small>
          </form>
        </main>
      ) : (
        <div className="grid min-h-[calc(100vh-65px)] grid-cols-1 md:grid-cols-[240px_1fr]">
          <aside className="flex flex-col gap-5 border-b border-border bg-secondary px-4 py-6 md:border-b-0 md:border-r md:py-8">
            <small className="eyebrow">WORKSPACE</small>

            <nav className="flex flex-row flex-wrap gap-1.5 md:flex-col">
              {visiblePages.map((p) => {
                const Icon = PAGE_ICONS[p];
                const selected = p === page;
                return (
                  <button
                    key={p}
                    type="button"
                    className={cn(
                      "flex items-center gap-2 rounded-md px-3 py-2 text-left text-sm font-medium transition-colors cursor-pointer",
                      selected
                        ? "selected bg-[#d8e3d5] text-[#153e34]"
                        : "text-[#24523e] hover:bg-[#d8e3d5]/60",
                    )}
                    onClick={() => {
                      setPage(p);
                      setError("");
                      setNotice("");
                    }}
                  >
                    <Icon className="size-4 shrink-0" aria-hidden="true" />
                    {p}
                  </button>
                );
              })}
            </nav>

            <div className="identity rounded-lg border border-border bg-card/80 p-3.5 text-sm shadow-2xs">
              <small className="eyebrow">ACTIVE IDENTITY</small>
              <strong className="text-base font-semibold text-foreground">
                {workspace.role}
              </strong>
              <small className="text-xs text-muted-foreground">
                Purpose · {workspace.purpose}
              </small>
              {roleDesc && (
                <p className="text-xs leading-snug text-muted-foreground">
                  {roleDesc.label}
                </p>
              )}

              {(isReviewer || preview) && (
                <label className="mt-1 space-y-1 text-xs font-semibold text-foreground">
                  Preview role
                  <select
                    className="w-full rounded-md border border-input bg-white px-2.5 py-1.5 text-sm font-normal text-foreground"
                    value={workspace.role}
                    onChange={(e) => {
                      void handleRolePreview(e.target.value);
                    }}
                  >
                    {PREVIEW_ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              <Button
                type="button"
                variant="secondary"
                size="sm"
                className="mt-1 w-full justify-start"
                onClick={handleCloseWorkspace}
              >
                <LogOut className="size-3.5" aria-hidden="true" />
                Close workspace
              </Button>
            </div>
          </aside>

          <main className="mx-auto w-full max-w-[1100px] px-4 py-8 sm:px-8">
            <div className="eyebrow">Synthetic patient / {patient}</div>
            <div className="mt-2 mb-6 flex flex-wrap items-center justify-between gap-3">
              <h1 className="font-serif text-3xl font-normal tracking-tight text-foreground sm:text-4xl">
                {PAGE_TITLES[page]}
              </h1>
              <span className="day">Day {workspace.day}</span>
            </div>

            {notice && (
              <Alert variant="success" role="status" className="mb-6">
                <CheckCircle2 aria-hidden="true" />
                <AlertDescription>{notice}</AlertDescription>
              </Alert>
            )}

            {page === "Timeline" && (
              <TimelineView
                workspace={workspace}
                queryDraft={queryDraft}
                lastQueryBudget={lastQueryBudget}
                result={result}
                working={working}
                onQuery={(draft) => {
                  void handleQuery(draft);
                }}
              />
            )}

            {page === "Comparison" && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <ComparisonView
                  workspace={workspace}
                  queryDraft={queryDraft}
                  lastQueryBudget={lastQueryBudget}
                  comparison={comparison}
                  working={working}
                  onCompare={(draft) => {
                    void handleCompare(draft);
                  }}
                />
              </Suspense>
            )}

            {page === "Work queue" && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <WorkQueueView
                  workspace={workspace}
                  nextDay={nextDay}
                  onNextDayChange={setNextDay}
                  working={working}
                  onRefresh={() => {
                    void fetchWorkspace(activeCredential, true);
                  }}
                  onResolveConflict={(reportedShort, currentShort) => {
                    void handleAction(
                      `conflicts/${reportedShort}/resolve?active=${currentShort}`,
                    );
                  }}
                  onAdvanceClock={(day) => {
                    void handleAction("clock", { day });
                  }}
                />
              </Suspense>
            )}

            {page === "Reviewer" && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <ReviewerView
                  workspace={workspace}
                  auditLog={auditLog}
                  auditDecisionFilter={auditDecisionFilter}
                  onAuditDecisionFilterChange={setAuditDecisionFilter}
                  onInspectAudit={(decisionId) => {
                    void fetchAudit(decisionId, true);
                  }}
                  onToggleGrant={(role, enabled) => {
                    void handleAction(`grants/${role}`, { enabled });
                  }}
                  onRetentionAction={(shortEventId, operation) => {
                    void handleAction(`evidence/${shortEventId}/${operation}`);
                  }}
                  working={working}
                />
              </Suspense>
            )}
          </main>
        </div>
      )}

      {error && (
        <div
          className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-md bg-destructive px-4 py-3 text-sm text-destructive-foreground shadow-lg"
          role="alert"
        >
          <AlertCircle className="size-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
