import React from "react";
import { AlertTriangle, FileText, GitCommitHorizontal, Link2 } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { shortId } from "@/humanize";
import type { ContextItem, Evidence } from "@/types";
import { cn } from "@/lib/utils";

export interface EvidenceCardProps {
  item: Evidence | ContextItem;
  showCurrentTag?: boolean;
  className?: string;
}

function kindBadgeVariant(
  kind: Evidence["kind"],
): "default" | "secondary" | "outline" | "warning" | "success" {
  switch (kind) {
    case "instruction":
      return "default";
    case "condition":
      return "warning";
    case "proposal":
      return "warning";
    case "report":
      return "outline";
    case "observation":
      return "secondary";
    default:
      return "secondary";
  }
}

export const EvidenceCard = React.memo(function EvidenceCard({
  item,
  showCurrentTag = false,
  className,
}: EvidenceCardProps) {
  const conditionText = item.condition?.trim();
  const governedId = item.governed_by || item.guard;
  const targetId = item.supersedes || item.target;

  return (
    <article
      className={cn(
        "app-article-vis rounded-lg border border-border bg-card p-4 space-y-2.5 shadow-2xs",
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Badge variant={kindBadgeVariant(item.kind)}>{item.kind}</Badge>
          <span>·</span>
          <span className="font-medium text-foreground">{item.actor}</span>
          <span>·</span>
          <span className="inline-flex items-center gap-1 font-mono text-xs">
            <FileText className="size-3 text-muted-foreground" aria-hidden="true" />
            {shortId(item.id)}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {showCurrentTag && item.kind === "instruction" && (
            <Badge variant={item.current ? "success" : "secondary"}>
              {item.current ? "Current" : "Superseded"}
            </Badge>
          )}
          {item.kind === "condition" && (
            <Badge variant={item.blocks_execution ? "warning" : "success"}>
              {item.blocks_execution ? "Blocking rule" : "Cleared / advisory"}
            </Badge>
          )}
        </div>
      </div>

      <p className="text-sm font-semibold leading-snug text-foreground">
        {item.body}
      </p>

      {conditionText && (
        <Alert variant="warning" className="py-2.5">
          <AlertTriangle aria-hidden="true" />
          <AlertTitle className="text-xs font-semibold">
            Governing safety condition
          </AlertTitle>
          <AlertDescription className="condition mt-1 text-xs font-medium">
            {conditionText}
          </AlertDescription>
        </Alert>
      )}

      {(governedId || targetId || (item.qualifiers && item.qualifiers.length > 0)) && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {governedId && (
            <Badge variant="outline">
              <Link2 className="size-3" aria-hidden="true" />
              Governed by {shortId(governedId)}
            </Badge>
          )}
          {targetId && (
            <Badge variant="outline">
              <GitCommitHorizontal className="size-3" aria-hidden="true" />
              {item.kind === "report" ? "Cites" : "Supersedes"}{" "}
              {shortId(targetId)}
            </Badge>
          )}
          {item.qualifiers?.map((q) => (
            <Badge
              key={`${q.relation}-${q.evidence}`}
              variant={
                q.relation === "temporary-exception" ? "warning" : "outline"
              }
            >
              {q.relation === "temporary-exception"
                ? `Temp exception: ${shortId(q.evidence)} (through Day ${q.until_day})`
                : `Requires: ${shortId(q.evidence)}`}
            </Badge>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 border-t border-border/60 pt-2 text-xs text-muted-foreground">
        <span>Effective day {item.effective}</span>
        <span>·</span>
        <span>Recorded day {item.recorded}</span>
      </div>
    </article>
  );
});
