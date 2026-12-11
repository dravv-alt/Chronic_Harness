import { useState } from "react";
import { FileCheck2, Layers } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EvidenceCard } from "@/components/EvidenceCard";
import { QueryControls } from "@/components/QueryControls";
import {
  CareSummaryKPIs,
  PacketIntegrityDiagram,
  RevisionLineageGraph,
  TokenBudgetGauge,
} from "@/components/visuals/VisualWidgets";
import type { Context, QueryDraft, Workspace } from "@/types";

export interface TimelineViewProps {
  workspace: Workspace;
  queryDraft: QueryDraft;
  lastQueryBudget: number;
  result?: Context;
  working?: boolean;
  onQuery: (draft: QueryDraft) => void;
}

export function TimelineView({
  workspace,
  queryDraft,
  lastQueryBudget,
  result,
  working = false,
  onQuery,
}: TimelineViewProps) {
  const [showOther, setShowOther] = useState(false);

  const instructions = workspace.timeline.filter(
    (item) => item.kind === "instruction",
  );
  const otherEvidence = workspace.timeline.filter(
    (item) => item.kind !== "instruction",
  );

  return (
    <div className="space-y-6">
      <CareSummaryKPIs workspace={workspace} />

      <RevisionLineageGraph timeline={workspace.timeline} />

      <Card>
        <CardHeader>
          <CardTitle>Historical context</CardTitle>
          <CardDescription>
            Query authorized patient memory across clinical effective dates and
            historical knowledge cutoffs within a token budget.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <QueryControls
            initialDraft={queryDraft}
            currentDay={workspace.day}
            submitLabel="Query memory"
            working={working}
            onSubmit={onQuery}
          />

          {result && (
            <div className="space-y-4 border-t border-border pt-4">
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <TokenBudgetGauge
                  tokens={result.tokens}
                  budget={lastQueryBudget}
                  status={result.status}
                  label="Returned packet token usage"
                />
                <PacketIntegrityDiagram
                  context={result}
                  title="Context packet dependency check"
                />
              </div>

              {result.items.length > 0 ? (
                <div className="space-y-3">
                  {result.items.map((item) => (
                    <EvidenceCard key={item.id} item={item} />
                  ))}
                </div>
              ) : (
                <p className="rounded-md border border-border bg-secondary/40 p-4 text-sm text-muted-foreground">
                  Insufficient authorized evidence within this budget.
                </p>
              )}

              <small className="block font-mono text-xs text-muted-foreground">
                Decision {result.decision}
              </small>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FileCheck2
                className="size-4 text-primary"
                aria-hidden="true"
              />
              <CardTitle>Documented instructions</CardTitle>
            </div>
            <Badge variant="outline">
              {instructions.length}{" "}
              {instructions.length === 1 ? "record" : "records"}
            </Badge>
          </div>
          <CardDescription>
            Chronological care schedule versions visible to your role, with
            active governing safety conditions attached.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {instructions.length > 0 ? (
            instructions.map((item) => (
              <EvidenceCard key={item.id} item={item} showCurrentTag />
            ))
          ) : (
            <p className="text-sm text-muted-foreground">
              No complete instructions available to this role.
            </p>
          )}
        </CardContent>
      </Card>

      <details
        className="rounded-lg border border-border bg-card p-5 shadow-xs"
        open={showOther}
        onToggle={(e) => setShowOther(e.currentTarget.open)}
      >
        <summary className="flex items-center justify-between gap-3 font-medium text-foreground">
          <span className="inline-flex items-center gap-2">
            <Layers className="size-4 text-primary" aria-hidden="true" />
            Other authorized evidence
          </span>
          <Badge variant="secondary">
            {otherEvidence.length}{" "}
            {otherEvidence.length === 1 ? "item" : "items"}
          </Badge>
        </summary>

        {showOther && (
          <div className="mt-4 space-y-3 border-t border-border pt-4">
            {otherEvidence.length > 0 ? (
              otherEvidence.map((item) => (
                <EvidenceCard key={item.id} item={item} />
              ))
            ) : (
              <p className="text-sm text-muted-foreground">
                No additional authorized conditions, reports, or observations.
              </p>
            )}
          </div>
        )}
      </details>
    </div>
  );
}
