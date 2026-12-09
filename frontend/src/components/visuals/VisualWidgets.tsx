import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  GitBranch,
  Info,
  Link2,
  ShieldAlert,
  ShieldCheck,
  Unlink,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  buildRevisionChains,
  describeBitemporalWindow,
  describePacketIntegrity,
  shortId,
  type RevisionGuardInfo,
} from "@/humanize";
import type { Context, Evidence, Workspace } from "@/types";
import { cn } from "@/lib/utils";

export function CareSummaryKPIs({ workspace }: { workspace: Workspace }) {
  const instructions = workspace.timeline.filter(
    (item) => item.kind === "instruction",
  );
  const activeInstructions = instructions.filter((item) => item.current).length;
  const supersededCount = Math.max(0, instructions.length - activeInstructions);

  const conditions = workspace.timeline.filter(
    (item) => item.kind === "condition",
  );
  const blockingConditions = conditions.filter(
    (item) => item.blocks_execution,
  ).length;

  const isReviewer = workspace.role === "reviewer";
  const openConflicts = workspace.conflicts.filter(
    (c) => c.state === "open",
  ).length;
  const resolvedConflicts = workspace.conflicts.filter(
    (c) => c.state === "resolved",
  ).length;
  const proposalCount = workspace.timeline.filter(
    (item) => item.kind === "proposal",
  ).length;

  const waitingTasks = workspace.tasks.filter(
    (t) => t.state === "waiting",
  ).length;
  const completedTasks = workspace.tasks.filter(
    (t) => t.state === "completed",
  ).length;
  const pendingTasks = workspace.tasks.filter(
    (t) => t.state === "pending" || t.state === "leased",
  ).length;
  const tasksVisible = isReviewer || workspace.role === "coordination";

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Card className="border-border/90">
        <CardHeader className="p-4 pb-2">
          <div className="flex items-center justify-between gap-2">
            <CardDescription className="text-xs font-semibold tracking-wide text-muted-foreground">
              Active Instructions
            </CardDescription>
            <CheckCircle2
              className="size-4 text-primary"
              aria-hidden="true"
            />
          </div>
          <CardTitle className="text-2xl font-semibold tabular-nums">
            {activeInstructions}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0 text-xs text-muted-foreground">
          {instructions.length > 0
            ? `${instructions.length} total documented (${supersededCount} superseded)`
            : "No complete schedule instructions in this role scope"}
        </CardContent>
      </Card>

      <Card className="border-border/90">
        <CardHeader className="p-4 pb-2">
          <div className="flex items-center justify-between gap-2">
            <CardDescription className="text-xs font-semibold tracking-wide text-muted-foreground">
              Governing Rules
            </CardDescription>
            {blockingConditions > 0 ? (
              <ShieldAlert
                className="size-4 text-[#8a6a1c]"
                aria-hidden="true"
              />
            ) : (
              <ShieldCheck
                className="size-4 text-primary"
                aria-hidden="true"
              />
            )}
          </div>
          <CardTitle className="text-2xl font-semibold tabular-nums">
            {conditions.length}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0 text-xs text-muted-foreground">
          {conditions.length === 0
            ? "No governing conditions visible to this role"
            : blockingConditions > 0
              ? `${blockingConditions} blocking execution pending review`
              : "All visible conditions cleared or advisory"}
        </CardContent>
      </Card>

      <Card className="border-border/90">
        <CardHeader className="p-4 pb-2">
          <div className="flex items-center justify-between gap-2">
            <CardDescription className="text-xs font-semibold tracking-wide text-muted-foreground">
              Open Discrepancies
            </CardDescription>
            <AlertTriangle
              className={cn(
                "size-4",
                openConflicts > 0 ? "text-destructive" : "text-muted-foreground",
              )}
              aria-hidden="true"
            />
          </div>
          <CardTitle className="text-2xl font-semibold tabular-nums">
            {isReviewer ? openConflicts : proposalCount}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0 text-xs text-muted-foreground">
          {isReviewer
            ? `${resolvedConflicts} resolved · ${openConflicts === 0 ? "no open conflicts" : "awaiting reviewer confirmation"}`
            : "Discrepancy reconciliation is reviewer-scoped"}
        </CardContent>
      </Card>

      <Card className="border-border/90">
        <CardHeader className="p-4 pb-2">
          <div className="flex items-center justify-between gap-2">
            <CardDescription className="text-xs font-semibold tracking-wide text-muted-foreground">
              Follow-up Tasks
            </CardDescription>
            <ClipboardList
              className="size-4 text-primary"
              aria-hidden="true"
            />
          </div>
          <CardTitle className="text-2xl font-semibold tabular-nums">
            {tasksVisible ? workspace.tasks.length : "—"}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0 text-xs text-muted-foreground">
          {!tasksVisible
            ? `Hidden for ${workspace.role} purpose (${workspace.purpose})`
            : workspace.tasks.length === 0
              ? "No follow-up tasks scheduled"
              : `${pendingTasks} queued · ${waitingTasks} waiting · ${completedTasks} completed`}
        </CardContent>
      </Card>
    </div>
  );
}

function guardBadgeVariant(
  guard: RevisionGuardInfo,
): "destructive" | "warning" | "success" | "secondary" {
  switch (guard.status) {
    case "blocking":
      return "warning";
    case "exception":
      return "warning";
    case "cleared":
      return "success";
    default:
      return "secondary";
  }
}

export function RevisionLineageGraph({ timeline }: { timeline: Evidence[] }) {
  const chains = buildRevisionChains(timeline);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <GitBranch className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>Instruction lineage &amp; governing rules</CardTitle>
          </div>
          <Badge variant="outline">
            {chains.length} {chains.length === 1 ? "chain" : "chains"}
          </Badge>
        </div>
        <CardDescription>
          Version trail from initial documented care plan through active
          amendments and attached safety gates.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {chains.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No complete instruction chains are visible within the current role
            permissions.
          </p>
        ) : (
          chains.map((chain) => (
            <div
              key={chain.rootId}
              className="rounded-lg border border-border bg-secondary/35 p-4 space-y-3"
            >
              <div className="flex flex-wrap items-stretch gap-2">
                {chain.nodes.map((node, index) => (
                  <React.Fragment key={node.id}>
                    <div
                      className={cn(
                        "flex min-w-[210px] flex-1 flex-col justify-between gap-2 rounded-md border p-3 transition-colors",
                        node.current
                          ? "border-primary/45 bg-card shadow-xs"
                          : "border-border bg-background/70 text-muted-foreground",
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold text-foreground">
                          {node.shortId}
                        </span>
                        <Badge
                          variant={node.current ? "success" : "secondary"}
                        >
                          {node.statusLabel}
                        </Badge>
                      </div>
                      <p className="text-sm font-medium leading-snug text-foreground">
                        {node.body}
                      </p>
                      <div className="flex flex-wrap items-center justify-between gap-1 text-xs text-muted-foreground">
                        <span>
                          Effective Day {node.effective} · Recorded Day{" "}
                          {node.recorded}
                        </span>
                        <span>by {node.actor}</span>
                      </div>
                    </div>
                    {index < chain.nodes.length - 1 && (
                      <div
                        className="flex items-center justify-center self-center px-1 text-muted-foreground"
                        aria-hidden="true"
                      >
                        <ArrowRight className="size-4" />
                      </div>
                    )}
                  </React.Fragment>
                ))}

                {chain.activeGuard && (
                  <>
                    <div
                      className="flex items-center justify-center self-center px-1 text-muted-foreground"
                      aria-hidden="true"
                    >
                      <ArrowRight className="size-4" />
                    </div>
                    <div className="flex min-w-[210px] flex-1 flex-col justify-between gap-2 rounded-md border border-[#a79354]/50 bg-[#f6f4e9] p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-1.5 font-mono text-xs font-semibold text-[#4c380d]">
                          {chain.activeGuard.blocksExecution ? (
                            <ShieldAlert
                              className="size-3.5"
                              aria-hidden="true"
                            />
                          ) : (
                            <ShieldCheck
                              className="size-3.5"
                              aria-hidden="true"
                            />
                          )}
                          {chain.activeGuard.shortId}
                        </span>
                        <Badge variant={guardBadgeVariant(chain.activeGuard)}>
                          {chain.activeGuard.statusLabel}
                        </Badge>
                      </div>
                      <p className="text-sm font-medium leading-snug text-[#3d3213]">
                        {chain.activeGuard.body}
                      </p>
                      <span className="text-xs text-[#5e4410]">
                        Governing rule attached to {shortId(chain.currentId)}
                      </span>
                    </div>
                  </>
                )}
              </div>

              {(chain.reports.length > 0 || chain.proposals.length > 0) && (
                <div className="flex flex-wrap items-center gap-2 border-t border-border/70 pt-2.5 text-xs">
                  <span className="font-medium text-muted-foreground">
                    Linked citations:
                  </span>
                  {chain.reports.map((report) => (
                    <Badge key={report.id} variant="outline">
                      Report {shortId(report.id)} cites{" "}
                      {report.target ? shortId(report.target) : "record"} (Day{" "}
                      {report.recorded})
                    </Badge>
                  ))}
                  {chain.proposals.map((proposal) => (
                    <Badge key={proposal.id} variant="warning">
                      Proposal {shortId(proposal.id)} disputes{" "}
                      {proposal.target ? shortId(proposal.target) : "record"}
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}

export function BitemporalAxisBar({
  effective,
  known,
  currentDay,
}: {
  effective: number;
  known: number;
  currentDay: number;
}) {
  const windowInfo = describeBitemporalWindow(known, effective, currentDay);
  const scaleMax = Math.max(currentDay, effective, known, 1);
  const effectivePct = Math.min(100, Math.max(0, (effective / scaleMax) * 100));
  const knownPct = Math.min(100, Math.max(0, (known / scaleMax) * 100));

  const badgeVariant =
    windowInfo.classification === "future"
      ? "destructive"
      : windowInfo.classification === "pre-correction"
        ? "warning"
        : windowInfo.classification === "historical"
          ? "secondary"
          : "success";

  return (
    <TooltipProvider>
      <div className="rounded-lg border border-border bg-secondary/35 p-4 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CalendarClock
                className="size-4 text-primary"
                aria-hidden="true"
              />
              <span className="text-sm font-semibold text-foreground">
                {windowInfo.title}
              </span>
              <Badge variant={badgeVariant}>{windowInfo.label}</Badge>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {windowInfo.summary}
            </p>
          </div>
          <span className="day">Clock Day {currentDay}</span>
        </div>

        <div className="space-y-2.5">
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <Tooltip>
                <TooltipTrigger asChild>
                  <span
                    tabIndex={0}
                    className="inline-flex cursor-help items-center gap-1 font-medium text-foreground underline decoration-dotted underline-offset-4"
                  >
                    Effective day cutoff (clinical validity)
                    <Info
                      className="size-3.5 text-muted-foreground"
                      aria-hidden="true"
                    />
                  </span>
                </TooltipTrigger>
                <TooltipContent>
                  Selects facts whose clinical start date is on or before Day{" "}
                  {effective}. Lower this to inspect what schedule was in effect
                  on an earlier date.
                </TooltipContent>
              </Tooltip>
              <span className="font-mono text-xs tabular-nums text-foreground">
                Day 0 → Day {effective} / {currentDay}
              </span>
            </div>
            <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-secondary">
              <div
                className={cn(
                  "h-full rounded-full transition-all",
                  effective > currentDay ? "bg-destructive" : "bg-primary",
                )}
                style={{ width: `${effectivePct}%` }}
              />
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <Tooltip>
                <TooltipTrigger asChild>
                  <span
                    tabIndex={0}
                    className="inline-flex cursor-help items-center gap-1 font-medium text-foreground underline decoration-dotted underline-offset-4"
                  >
                    Known by day cutoff (system belief rollback)
                    <Info
                      className="size-3.5 text-muted-foreground"
                      aria-hidden="true"
                    />
                  </span>
                </TooltipTrigger>
                <TooltipContent>
                  Reconstructs historical system belief as of Day {known}. Any
                  amendments or backdated corrections recorded after Day {known}{" "}
                  are excluded.
                </TooltipContent>
              </Tooltip>
              <span className="font-mono text-xs tabular-nums text-foreground">
                Day 0 → Day {known} / {currentDay}
              </span>
            </div>
            <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-secondary">
              <div
                className={cn(
                  "h-full rounded-full transition-all",
                  known > currentDay
                    ? "bg-destructive"
                    : known < currentDay
                      ? "bg-[#a79354]"
                      : "bg-[#235943]",
                )}
                style={{ width: `${knownPct}%` }}
              />
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
          <span>Day 0 (trajectory start)</span>
          <span>Effective: Day {effective}</span>
          <span>Known by: Day {known}</span>
          <span>Current day: Day {currentDay}</span>
        </div>
      </div>
    </TooltipProvider>
  );
}

export function TokenBudgetGauge({
  tokens,
  budget,
  status,
  label = "Context packet budget",
}: {
  tokens: number;
  budget: number;
  status?: string;
  label?: string;
}) {
  const safeBudget = Math.max(1, budget);
  const used = Math.max(0, tokens);
  const withinBudget = Math.min(used, safeBudget);
  const headroom = Math.max(0, safeBudget - used);
  const overage = Math.max(0, used - safeBudget);
  const pct = Math.min(100, Math.round((used / safeBudget) * 100));

  const chartData = [
    {
      name: "Tokens",
      Used: withinBudget,
      Headroom: headroom,
      Overage: overage,
    },
  ];

  return (
    <div className="rounded-lg border border-border bg-card p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-foreground">{label}</p>
          <p className="text-xs text-muted-foreground">
            {used} tokens packed · {headroom} headroom remaining ({safeBudget}{" "}
            budget{status ? ` · ${status}` : ""})
          </p>
        </div>
        <Badge
          variant={
            overage > 0 ? "destructive" : pct > 85 ? "warning" : "success"
          }
        >
          {pct}% used
        </Badge>
      </div>

      <Progress
        value={withinBudget}
        max={safeBudget}
        indicatorClassName={overage > 0 ? "bg-destructive" : "bg-primary"}
      />

      <div className="h-[140px] w-full min-w-0">
        <ResponsiveContainer width="100%" height={140} minWidth={0}>
          <BarChart
            data={chartData}
            layout="vertical"
            margin={{ top: 8, right: 16, left: 8, bottom: 8 }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              horizontal={false}
              stroke="#d7dccf"
            />
            <XAxis
              type="number"
              domain={[0, Math.max(safeBudget, used)]}
              tick={{ fontSize: 11, fill: "#486456" }}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={58}
              tick={{ fontSize: 11, fill: "#192e29" }}
            />
            <RechartsTooltip
              contentStyle={{
                backgroundColor: "#fffef9",
                borderColor: "#cdd5c9",
                borderRadius: "6px",
                fontSize: "12px",
              }}
            />
            <Bar
              dataKey="Used"
              stackId="budget"
              fill="#153e34"
              radius={[4, 0, 0, 4]}
              isAnimationActive={false}
            />
            <Bar
              dataKey="Headroom"
              stackId="budget"
              fill="#d8e3d5"
              radius={[0, 4, 4, 0]}
              isAnimationActive={false}
            />
            {overage > 0 && (
              <Bar
                dataKey="Overage"
                stackId="budget"
                fill="#692e28"
                radius={[0, 4, 4, 0]}
                isAnimationActive={false}
              />
            )}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function PacketIntegrityDiagram({
  context,
  title = "Governing dependency integrity",
}: {
  context: Context;
  title?: string;
}) {
  const report = describePacketIntegrity(context);

  const badgeVariant =
    report.status === "intact"
      ? "success"
      : report.status === "detached"
        ? "destructive"
        : "secondary";

  const statusText =
    report.status === "intact"
      ? `${report.attachedCount} Attached`
      : report.status === "detached"
        ? `${report.detachedCount} Detached`
        : "Empty";

  return (
    <div className="rounded-lg border border-border bg-secondary/30 p-3.5 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wide text-foreground">
          {title}
        </span>
        <Badge variant={badgeVariant}>{statusText}</Badge>
      </div>

      {report.status === "detached" && (
        <Alert variant="destructive">
          <AlertTriangle aria-hidden="true" />
          <AlertTitle>Detached safety condition</AlertTitle>
          <AlertDescription>{report.summary}</AlertDescription>
        </Alert>
      )}

      {report.links.length === 0 ? (
        <p className="text-xs text-muted-foreground">{report.summary}</p>
      ) : (
        <div className="space-y-1.5">
          {report.links.map((link) => (
            <div
              key={`${link.instructionId}-${link.targetId}-${link.kind}`}
              className={cn(
                "flex flex-wrap items-center justify-between gap-2 rounded-md border px-2.5 py-1.5 text-xs",
                link.attached
                  ? "border-[#235943]/30 bg-card text-foreground"
                  : "border-destructive/40 bg-[#fdf3f2] text-destructive",
              )}
            >
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-mono font-semibold">
                  {link.instructionLabel}
                </span>
                <ArrowRight
                  className="size-3 text-muted-foreground"
                  aria-hidden="true"
                />
                <span className="text-muted-foreground">
                  {link.kind === "governed_by"
                    ? "governed by"
                    : link.relation === "temporary-exception"
                      ? `temp exception (through Day ${link.untilDay ?? "?"})`
                      : "requires"}
                </span>
                <ArrowRight
                  className="size-3 text-muted-foreground"
                  aria-hidden="true"
                />
                <span className="font-mono font-semibold">
                  {link.targetLabel}
                </span>
              </div>
              <Badge variant={link.attached ? "success" : "destructive"}>
                {link.attached ? (
                  <>
                    <Link2 className="size-3" aria-hidden="true" />
                    Attached
                  </>
                ) : (
                  <>
                    <Unlink className="size-3" aria-hidden="true" />
                    Detached
                  </>
                )}
              </Badge>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
