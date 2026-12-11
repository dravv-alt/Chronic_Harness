import { useMemo, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Lock,
  Radio,
  Search,
  Shield,
  Trash2,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  describeRole,
  humanizeAuditEntry,
  shortId,
  type AuditCategory,
  type LifecycleTone,
} from "@/humanize";
import type { Audit, RoleName, Workspace } from "@/types";
import { cn } from "@/lib/utils";

export interface ReviewerViewProps {
  workspace: Workspace;
  auditLog: Audit[];
  auditDecisionFilter: string;
  onAuditDecisionFilterChange: (value: string) => void;
  onInspectAudit: (decisionId: string) => void;
  onToggleGrant: (role: RoleName, nextEnabled: boolean) => void;
  onRetentionAction: (
    shortEventId: string,
    operation: "restrict" | "delete",
  ) => void;
  working?: boolean;
}

const AUDIT_CATEGORIES: readonly { key: "all" | AuditCategory; label: string }[] =
  [
    { key: "all", label: "All" },
    { key: "governance", label: "Governance" },
    { key: "execution", label: "Execution" },
    { key: "query", label: "Queries" },
    { key: "access", label: "Access" },
    { key: "retention", label: "Retention" },
    { key: "ingestion", label: "Ingestion" },
    { key: "denial", label: "Denials" },
  ];

function toneToBadgeVariant(
  tone: LifecycleTone,
): "default" | "secondary" | "destructive" | "outline" | "success" | "warning" {
  switch (tone) {
    case "success":
      return "success";
    case "warning":
      return "warning";
    case "destructive":
      return "destructive";
    case "info":
      return "default";
    default:
      return "secondary";
  }
}

export function ReviewerView({
  workspace,
  auditLog,
  auditDecisionFilter,
  onAuditDecisionFilterChange,
  onInspectAudit,
  onToggleGrant,
  onRetentionAction,
  working = false,
}: ReviewerViewProps) {
  const [selectedRecordId, setSelectedRecordId] = useState<string>("");
  const [confirmOp, setConfirmOp] = useState<"restrict" | "delete" | null>(
    null,
  );
  const [categoryFilter, setCategoryFilter] = useState<"all" | AuditCategory>(
    "all",
  );

  const selectedItem = useMemo(
    () => workspace.timeline.find((item) => item.id === selectedRecordId),
    [workspace.timeline, selectedRecordId],
  );

  const retentionImpact = useMemo(() => {
    if (!selectedItem) return undefined;
    const quotingReports = workspace.timeline.filter(
      (item) => item.kind === "report" && item.target === selectedItem.id,
    );
    const governedInstructions = workspace.timeline.filter(
      (item) => item.kind === "instruction" && item.guard === selectedItem.id,
    );
    const openConflicts = workspace.conflicts.filter(
      (conflict) =>
        conflict.state === "open" &&
        (conflict.reported === selectedItem.id ||
          conflict.current === selectedItem.id),
    );
    return {
      quotingReports,
      governedInstructions,
      openConflicts,
    };
  }, [selectedItem, workspace.timeline, workspace.conflicts]);

  const deliveries = workspace.deliveries;
  const syncedCount = deliveries.filter((d) => !d.stale).length;
  const syncPct =
    deliveries.length > 0
      ? Math.round((syncedCount / deliveries.length) * 100)
      : 100;

  const humanizedAudit = useMemo(
    () => auditLog.map((entry) => ({ raw: entry, view: humanizeAuditEntry(entry) })),
    [auditLog],
  );

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = { all: humanizedAudit.length };
    for (const item of humanizedAudit) {
      counts[item.view.category] = (counts[item.view.category] ?? 0) + 1;
    }
    return counts;
  }, [humanizedAudit]);

  const filteredAudit = useMemo(() => {
    if (categoryFilter === "all") return humanizedAudit;
    return humanizedAudit.filter(
      (entry) => entry.view.category === categoryFilter,
    );
  }, [humanizedAudit, categoryFilter]);

  function handleInspectSubmit(e: FormEvent) {
    e.preventDefault();
    onInspectAudit(auditDecisionFilter);
  }

  function handleConfirmRetention() {
    if (!selectedItem || !confirmOp) return;
    const targetShortId = shortId(selectedItem.id);
    const op = confirmOp;
    setConfirmOp(null);
    setSelectedRecordId("");
    onRetentionAction(targetShortId, op);
  }

  return (
    <div className="space-y-6">
      <Alert>
        <Shield aria-hidden="true" />
        <AlertTitle>Purpose-scoped reviewer inspection</AlertTitle>
        <AlertDescription>
          Manage role capability grants, inspect agent delivery sync, apply
          evidence retention controls, and review immutable decision receipts.
        </AlertDescription>
      </Alert>

      <Card>
        <CardHeader>
          <CardTitle>Agent access</CardTitle>
          <CardDescription>
            Role-capability access matrix. Revoking or restoring a grant bumps
            its policy version and immediately gates downstream reads.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Role &amp; purpose</TableHead>
                <TableHead>Readable categories</TableHead>
                <TableHead>Write permissions</TableHead>
                <TableHead>Policy</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Grant toggle</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {workspace.grants.map((grant) => {
                const roleInfo = describeRole(grant.role);
                const isReviewerRole = grant.role === "reviewer";

                return (
                  <TableRow key={grant.role}>
                    <TableCell>
                      <div className="space-y-0.5">
                        <div className="font-semibold text-foreground">
                          {grant.role}
                        </div>
                        <div className="text-xs text-muted-foreground">
                          {roleInfo.label} ({roleInfo.purpose})
                        </div>
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {grant.categories.map((cat) => (
                          <Badge key={cat} variant="outline">
                            {cat}
                          </Badge>
                        ))}
                      </div>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      {roleInfo.canWrite.length > 0
                        ? roleInfo.canWrite.join(", ")
                        : "Read-only"}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">
                      v{grant.version}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={grant.enabled ? "success" : "destructive"}
                      >
                        {grant.enabled ? "active" : "revoked"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      {isReviewerRole ? (
                        <Badge variant="secondary">Protected</Badge>
                      ) : (
                        <button
                          type="button"
                          role="switch"
                          aria-checked={grant.enabled}
                          aria-label={`${grant.enabled ? "Revoke" : "Restore"} ${grant.role} access`}
                          disabled={working}
                          onClick={() =>
                            onToggleGrant(grant.role, !grant.enabled)
                          }
                          className={cn(
                            "inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer disabled:opacity-50",
                            grant.enabled
                              ? "border-[#235943]/40 bg-[#e3ead6] text-[#153e34]"
                              : "border-destructive/40 bg-[#fdf3f2] text-destructive",
                          )}
                        >
                          <span
                            className={cn(
                              "inline-block size-2.5 rounded-full transition-colors",
                              grant.enabled ? "bg-[#235943]" : "bg-destructive",
                            )}
                          />
                          {grant.enabled ? "Revoke" : "Restore"}
                        </button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Last delivered instructions</CardTitle>
              <CardDescription>
                Agent delivery sync tracks whether live reads returned the
                newest documented head.
              </CardDescription>
            </div>
            <Badge
              variant={
                deliveries.length === 0
                  ? "secondary"
                  : syncedCount === deliveries.length
                    ? "success"
                    : "warning"
              }
            >
              {deliveries.length === 0
                ? "No deliveries yet"
                : `${syncedCount}/${deliveries.length} synchronized`}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {deliveries.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No live instruction has been returned to an agent yet.
            </p>
          ) : (
            <>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
                    <Radio className="size-3.5 text-primary" aria-hidden="true" />
                    Agent delivery sync
                  </span>
                  <span>{syncPct}% current</span>
                </div>
                <Progress value={syncPct} max={100} />
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {deliveries.map((d) => (
                  <div
                    key={d.role + d.delivered}
                    className={cn(
                      "rounded-md border p-3.5 space-y-1.5",
                      d.stale
                        ? "border-[#a79354]/60 bg-[#f6f4e9]"
                        : "border-[#235943]/30 bg-secondary/30",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <strong className="text-sm font-semibold text-foreground">
                        {d.role}
                      </strong>
                      <Badge variant={d.stale ? "warning" : "success"}>
                        {d.stale ? "Refresh needed" : "Current version delivered"}
                      </Badge>
                    </div>
                    <p className="text-xs text-foreground">
                      Received {shortId(d.delivered)} on day {d.day}. Current
                      version is {shortId(d.current)}.
                    </p>
                    <small className="block font-mono text-[11px] text-muted-foreground">
                      Decision {d.decision}
                    </small>
                  </div>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Evidence retention</CardTitle>
          <CardDescription>
            Withdraw access to a source or erase its stored text and dependent
            quotations. A receipt preserves the decision.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-2 lg:col-span-6">
            <p className="text-xs font-semibold text-foreground">
              Select source record ({workspace.timeline.length})
            </p>
            <div className="max-h-64 space-y-1.5 overflow-y-auto rounded-md border border-border bg-secondary/20 p-2">
              {workspace.timeline.map((item) => {
                const isSelected = item.id === selectedRecordId;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() =>
                      setSelectedRecordId(isSelected ? "" : item.id)
                    }
                    className={cn(
                      "flex w-full items-center justify-between gap-2 rounded-md border px-3 py-2 text-left text-xs transition-colors cursor-pointer",
                      isSelected
                        ? "border-primary bg-accent text-accent-foreground"
                        : "border-transparent bg-card text-foreground hover:border-border",
                    )}
                  >
                    <span className="truncate font-mono font-medium">
                      {shortId(item.id)}
                    </span>
                    <span className="flex shrink-0 items-center gap-1.5 text-muted-foreground">
                      <Badge variant="outline">{item.kind}</Badge>
                      <span>Day {item.effective}</span>
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-3 lg:col-span-6">
            <p className="text-xs font-semibold text-foreground">
              Retention impact preview
            </p>
            {selectedItem && retentionImpact ? (
              <div className="rounded-md border border-border bg-secondary/25 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-foreground">
                    {shortId(selectedItem.id)}
                  </span>
                  <Badge variant="outline">{selectedItem.kind}</Badge>
                </div>
                <p className="text-sm text-foreground">{selectedItem.body}</p>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  <li>
                    • Dependent quoting reports affected:{" "}
                    <strong className="text-foreground">
                      {retentionImpact.quotingReports.length}
                    </strong>
                  </li>
                  <li>
                    • Instructions governed by this record:{" "}
                    <strong className="text-foreground">
                      {retentionImpact.governedInstructions.length}
                    </strong>
                  </li>
                  <li>
                    • Open conflicts referencing this record:{" "}
                    <strong className="text-foreground">
                      {retentionImpact.openConflicts.length}
                    </strong>
                  </li>
                </ul>

                {(retentionImpact.governedInstructions.length > 0 ||
                  retentionImpact.openConflicts.length > 0) && (
                  <Alert variant="warning" className="py-2">
                    <AlertTriangle aria-hidden="true" />
                    <AlertDescription className="text-xs">
                      Withdrawing or deleting a governing condition or disputed
                      record can keep dependent follow-up tasks blocked until a
                      revision is issued.
                    </AlertDescription>
                  </Alert>
                )}

                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={working}
                    onClick={() => setConfirmOp("restrict")}
                  >
                    <Lock className="size-3.5" aria-hidden="true" />
                    Restrict access
                  </Button>
                  <Button
                    type="button"
                    variant="destructive"
                    disabled={working}
                    onClick={() => setConfirmOp("delete")}
                  >
                    <Trash2 className="size-3.5" aria-hidden="true" />
                    Delete evidence
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex h-44 items-center justify-center rounded-md border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
                Choose a source record on the left to preview cascading impact
                before restricting or deleting.
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <Dialog
        open={confirmOp !== null}
        onOpenChange={(open) => {
          if (!open) setConfirmOp(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {confirmOp === "delete"
                ? "Confirm permanent evidence deletion"
                : "Confirm access restriction"}
            </DialogTitle>
            <DialogDescription>
              {selectedItem
                ? confirmOp === "delete"
                  ? `Erase stored text, fingerprint, and dependent quotations for ${shortId(selectedItem.id)}? A tombstone and decision receipt remain in the ledger.`
                  : `Withdraw agent readability for ${shortId(selectedItem.id)} and any quoting reports? There is no self-service unrestrict action.`
                : ""}
            </DialogDescription>
          </DialogHeader>
          {selectedItem && retentionImpact && (
            <div className="rounded-md border border-border bg-secondary/35 p-3 text-xs space-y-1">
              <div>
                <strong>Record:</strong> {shortId(selectedItem.id)} (
                {selectedItem.kind})
              </div>
              <div>
                <strong>Cascading quotations:</strong>{" "}
                {retentionImpact.quotingReports.length}
              </div>
              <div>
                <strong>Governed instructions:</strong>{" "}
                {retentionImpact.governedInstructions.length}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmOp(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant={confirmOp === "delete" ? "destructive" : "default"}
              disabled={working}
              onClick={handleConfirmRetention}
            >
              {confirmOp === "delete" ? "Confirm delete" : "Confirm restrict"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Card>
        <CardHeader>
          <CardTitle>Decision history</CardTitle>
          <CardDescription>
            Human-readable compliance audit stream with category filters and
            expandable cryptographic/policy receipts.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={handleInspectSubmit}
          >
            <div className="min-w-[240px] flex-1 space-y-1.5">
              <label
                htmlFor="audit-decision-filter"
                className="block text-xs font-semibold text-foreground"
              >
                Decision ID
              </label>
              <Input
                id="audit-decision-filter"
                placeholder="All recent decisions"
                value={auditDecisionFilter}
                onChange={(e) => onAuditDecisionFilterChange(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={working}>
              <Search className="size-4" aria-hidden="true" />
              Inspect
            </Button>
          </form>

          <div
            className="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Filter audit entries by category"
          >
            {AUDIT_CATEGORIES.map((cat) => {
              const count = categoryCounts[cat.key] ?? 0;
              const active = categoryFilter === cat.key;
              return (
                <Button
                  key={cat.key}
                  type="button"
                  size="sm"
                  variant={active ? "default" : "outline"}
                  onClick={() => setCategoryFilter(cat.key)}
                >
                  {cat.label} ({count})
                </Button>
              );
            })}
          </div>

          <div className="space-y-2.5">
            {filteredAudit.length > 0 ? (
              filteredAudit.map(({ raw, view }) => (
                <article
                  key={raw.id}
                  className="app-article-vis rounded-md border border-border bg-secondary/20 p-3.5 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={toneToBadgeVariant(view.tone)}>
                        {view.operationLabel}
                      </Badge>
                      <span className="text-xs font-medium text-foreground">
                        Day {view.day} · {view.actor} ({view.purpose})
                      </span>
                    </div>
                    <Badge variant="outline">{view.policy}</Badge>
                  </div>

                  <p className="text-sm text-foreground">{view.sentence}</p>

                  {view.shortRefs.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      <span className="text-muted-foreground">Refs:</span>
                      {view.shortRefs.map((ref, idx) => (
                        <Badge key={`${ref}-${idx}`} variant="secondary">
                          {ref}
                        </Badge>
                      ))}
                    </div>
                  )}

                  <details className="rounded border border-border/70 bg-card px-3 py-1.5 text-xs">
                    <summary className="flex items-center justify-between gap-2 font-medium text-muted-foreground">
                      <span>Raw receipt ({raw.id.slice(0, 12)}…)</span>
                      <ChevronDown className="size-3.5" aria-hidden="true" />
                    </summary>
                    <dl className="mt-2 grid grid-cols-1 gap-1 border-t border-border/60 pt-2 font-mono text-[11px] text-muted-foreground sm:grid-cols-2">
                      <div>
                        <dt className="font-semibold text-foreground">
                          Receipt ID
                        </dt>
                        <dd className="break-all">{raw.id}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-foreground">
                          Operation
                        </dt>
                        <dd>{raw.operation}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-foreground">
                          Reason
                        </dt>
                        <dd>{raw.reason}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-foreground">Refs</dt>
                        <dd className="break-all">{raw.refs || "[]"}</dd>
                      </div>
                      {raw.at && (
                        <div className="sm:col-span-2">
                          <dt className="font-semibold text-foreground">
                            Timestamp
                          </dt>
                          <dd>{raw.at}</dd>
                        </div>
                      )}
                    </dl>
                  </details>
                </article>
              ))
            ) : (
              <div className="flex items-center gap-2 rounded-md border border-border bg-secondary/20 p-4 text-sm text-muted-foreground">
                <CheckCircle2 className="size-4" aria-hidden="true" />
                No audit receipts match the selected filter.
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export default ReviewerView;
