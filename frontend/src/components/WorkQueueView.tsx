import type { FormEvent } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  FastForward,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  describeTaskGates,
  shortId,
  type GateStatus,
} from "@/humanize";
import type { Task, Workspace } from "@/types";
import { cn } from "@/lib/utils";

export interface WorkQueueViewProps {
  workspace: Workspace;
  nextDay: number;
  onNextDayChange: (day: number) => void;
  working?: boolean;
  onRefresh: () => void;
  onResolveConflict: (reportedShortId: string, currentShortId: string) => void;
  onAdvanceClock: (day: number) => void;
}

function taskBadgeVariant(
  state: Task["state"],
): "success" | "warning" | "destructive" | "secondary" | "outline" {
  switch (state) {
    case "completed":
      return "success";
    case "waiting":
      return "warning";
    case "cancelled":
      return "destructive";
    case "leased":
      return "outline";
    default:
      return "secondary";
  }
}

function GateIcon({ status }: { status: GateStatus }) {
  if (status === "passed") {
    return (
      <CheckCircle2
        className="size-4 shrink-0 text-[#235943]"
        aria-hidden="true"
      />
    );
  }
  if (status === "blocked") {
    return (
      <XCircle className="size-4 shrink-0 text-destructive" aria-hidden="true" />
    );
  }
  return (
    <Clock className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
  );
}

function TaskLifecycleStepper({ task }: { task: Task }) {
  const isCancelled = task.state === "cancelled";
  const isCompleted = task.state === "completed";
  const isWaiting = task.state === "waiting";
  const isLeased = task.state === "leased";

  const steps = [
    {
      label: "Pending",
      reached: true,
      active: task.state === "pending",
    },
    {
      label: "Leased",
      reached: isLeased || isWaiting || isCompleted || isCancelled,
      active: isLeased,
    },
    {
      label: "Gate check",
      reached: isWaiting || isCompleted || isCancelled,
      active: isWaiting,
    },
    {
      label: isCancelled ? "Cancelled" : "Completed",
      reached: isCompleted || isCancelled,
      active: isCompleted || isCancelled,
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {steps.map((step, index) => (
        <div
          key={step.label}
          className={cn(
            "flex items-center gap-2 rounded-md border px-2.5 py-2 text-xs",
            step.active && isCancelled
              ? "border-destructive/40 bg-[#fdf3f2] text-destructive font-semibold"
              : step.active && isWaiting
                ? "border-[#a79354]/60 bg-[#f6f4e9] text-[#4c380d] font-semibold"
                : step.active && isCompleted
                  ? "border-[#235943]/40 bg-[#edf3ec] text-[#153e34] font-semibold"
                  : step.reached
                    ? "border-primary/35 bg-secondary/45 text-foreground font-medium"
                    : "border-border bg-background/60 text-muted-foreground",
          )}
        >
          <span
            className={cn(
              "inline-flex size-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold",
              step.active && isCancelled
                ? "bg-destructive text-destructive-foreground"
                : step.active && isWaiting
                  ? "bg-[#a79354] text-white"
                  : step.reached
                    ? "bg-primary text-primary-foreground"
                    : "bg-secondary text-muted-foreground",
            )}
          >
            {index + 1}
          </span>
          <span className="truncate">{step.label}</span>
        </div>
      ))}
    </div>
  );
}

export function WorkQueueView({
  workspace,
  nextDay,
  onNextDayChange,
  working = false,
  onRefresh,
  onResolveConflict,
  onAdvanceClock,
}: WorkQueueViewProps) {
  const isReviewer = workspace.role === "reviewer";

  function handleClockSubmit(e: FormEvent) {
    e.preventDefault();
    onAdvanceClock(nextDay);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Scheduled follow-ups</CardTitle>
              <CardDescription>
                Worker execution re-verifies all four safety gates at the due
                day before committing an outbox action.
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={working}
              onClick={onRefresh}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Refresh
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {workspace.tasks.length > 0 ? (
            workspace.tasks.map((task) => {
              const summary = describeTaskGates(task, workspace);

              return (
                <article
                  key={task.id}
                  className="app-article-vis rounded-lg border border-border bg-secondary/20 p-4 space-y-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-serif text-base font-medium text-foreground">
                          {shortId(task.id)} follow-up
                        </h3>
                        <Badge variant={taskBadgeVariant(task.state)}>
                          {task.state}
                        </Badge>
                      </div>
                      <p className="text-sm text-foreground">
                        {summary.reasonText}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Due day {task.due} · {task.attempts} execution attempts
                        · Worker status: {task.reason}
                      </p>
                    </div>
                  </div>

                  <TaskLifecycleStepper task={task} />

                  <div className="space-y-2">
                    <p className="text-xs font-semibold text-muted-foreground">
                      Four-gate execution verification
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                      {summary.gates.map((gate) => (
                        <div
                          key={gate.key}
                          className={cn(
                            "rounded-md border p-2.5 text-xs space-y-1",
                            gate.status === "passed"
                              ? "border-[#235943]/30 bg-card"
                              : gate.status === "blocked"
                                ? "border-destructive/40 bg-[#fdf3f2]"
                                : "border-border bg-background/70",
                          )}
                        >
                          <div className="flex items-center justify-between gap-1.5">
                            <span className="font-semibold text-foreground">
                              {gate.label}
                            </span>
                            <GateIcon status={gate.status} />
                          </div>
                          <p className="leading-snug text-muted-foreground">
                            {gate.detail}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                </article>
              );
            })
          ) : (
            <p className="text-sm text-muted-foreground">
              No follow-ups visible to this role.
            </p>
          )}
        </CardContent>
      </Card>

      {isReviewer && (
        <>
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <AlertTriangle
                  className="size-4 text-[#8a6a1c]"
                  aria-hidden="true"
                />
                <CardTitle>Discrepancies</CardTitle>
              </div>
              <CardDescription>
                Compare reported or stale quotations against the current
                documented instruction before releasing held follow-ups.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {workspace.conflicts.length > 0 ? (
                workspace.conflicts.map((conflict) => {
                  const reportedItem = workspace.timeline.find(
                    (e) => e.id === conflict.reported,
                  );
                  const currentItem = workspace.timeline.find(
                    (e) => e.id === conflict.current,
                  );

                  return (
                    <article
                      key={conflict.id}
                      className="rounded-lg border border-border bg-secondary/20 p-4 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <strong className="text-sm font-semibold text-foreground">
                          {shortId(conflict.reported)} conflicts with{" "}
                          {shortId(conflict.current)}
                        </strong>
                        <Badge
                          variant={
                            conflict.state === "open" ? "warning" : "success"
                          }
                        >
                          {conflict.state}
                        </Badge>
                      </div>

                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        <div className="rounded-md border border-[#a79354]/50 bg-[#f6f4e9] p-3 space-y-1">
                          <div className="flex items-center justify-between gap-2 text-xs font-semibold text-[#4c380d]">
                            <span>Reported / disputed claim</span>
                            <span className="font-mono">
                              {shortId(conflict.reported)}
                            </span>
                          </div>
                          <p className="text-sm font-medium text-[#3d3213]">
                            {reportedItem?.body ??
                              "Record details unavailable in current snapshot."}
                          </p>
                          {reportedItem && (
                            <p className="text-xs text-[#5e4410]">
                              {reportedItem.kind} by {reportedItem.actor} ·
                              Effective Day {reportedItem.effective}
                            </p>
                          )}
                        </div>

                        <div className="rounded-md border border-[#235943]/35 bg-card p-3 space-y-1">
                          <div className="flex items-center justify-between gap-2 text-xs font-semibold text-primary">
                            <span>Current documented version</span>
                            <span className="font-mono">
                              {shortId(conflict.current)}
                            </span>
                          </div>
                          <p className="text-sm font-medium text-foreground">
                            {currentItem?.body ??
                              "Documented head unavailable in current snapshot."}
                          </p>
                          {currentItem && (
                            <p className="text-xs text-muted-foreground">
                              {currentItem.kind} by {currentItem.actor} ·
                              Effective Day {currentItem.effective}
                            </p>
                          )}
                        </div>
                      </div>

                      {conflict.state === "open" && (
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                            <ShieldAlert
                              className="size-3.5 text-[#8a6a1c]"
                              aria-hidden="true"
                            />
                            Confirming re-queues waiting follow-ups on{" "}
                            {shortId(conflict.current)}.
                          </span>
                          <Button
                            type="button"
                            disabled={working}
                            onClick={() =>
                              onResolveConflict(
                                shortId(conflict.reported),
                                shortId(conflict.current),
                              )
                            }
                          >
                            <Check className="size-4" aria-hidden="true" />
                            Confirm documented version
                          </Button>
                        </div>
                      )}
                    </article>
                  );
                })
              ) : (
                <p className="text-sm text-muted-foreground">
                  No discrepancies recorded for this patient trajectory.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Simulation clock</CardTitle>
                  <CardDescription>
                    Advance simulated patient time to trigger due follow-ups and
                    apply record expiration rules.
                  </CardDescription>
                </div>
                <span className="day">Day {workspace.day}</span>
              </div>
            </CardHeader>
            <CardContent>
              <form
                className="flex flex-wrap items-end gap-3"
                onSubmit={handleClockSubmit}
              >
                <div className="space-y-1.5">
                  <label
                    htmlFor="simulation-clock-day"
                    className="block text-xs font-semibold text-foreground"
                  >
                    Advance to day
                  </label>
                  <Input
                    id="simulation-clock-day"
                    type="number"
                    className="w-32"
                    min={workspace.day}
                    max={36500}
                    value={nextDay}
                    onChange={(e) => onNextDayChange(Number(e.target.value))}
                  />
                </div>
                <Button type="submit" disabled={working}>
                  <FastForward className="size-4" aria-hidden="true" />
                  Advance clock
                </Button>
              </form>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}

export default WorkQueueView;
