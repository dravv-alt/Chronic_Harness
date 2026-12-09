import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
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
import { EvidenceCard } from "@/components/EvidenceCard";
import { QueryControls } from "@/components/QueryControls";
import { PacketIntegrityDiagram } from "@/components/visuals/VisualWidgets";
import { describePacketIntegrity } from "@/humanize";
import type { CompareResult, QueryDraft, Workspace } from "@/types";

export interface ComparisonViewProps {
  workspace: Workspace;
  queryDraft: QueryDraft;
  lastQueryBudget: number;
  comparison?: CompareResult;
  working?: boolean;
  onCompare: (draft: QueryDraft) => void;
}

export function ComparisonView({
  workspace,
  queryDraft,
  lastQueryBudget,
  comparison,
  working = false,
  onCompare,
}: ComparisonViewProps) {
  const bm25 = comparison?.bm25;
  const governed = comparison?.governed;
  const bm25Integrity = bm25 ? describePacketIntegrity(bm25) : undefined;
  const governedIntegrity = governed
    ? describePacketIntegrity(governed)
    : undefined;

  const tokenChartData =
    bm25 && governed
      ? [
          {
            method: "BM25 retrieval",
            Tokens: bm25.tokens,
            Budget: lastQueryBudget,
          },
          {
            method: "Governed memory",
            Tokens: governed.tokens,
            Budget: lastQueryBudget,
          },
        ]
      : [];

  const integrityChartData =
    bm25Integrity && governedIntegrity
      ? [
          {
            method: "BM25 retrieval",
            Attached: bm25Integrity.attachedCount,
            Detached: bm25Integrity.detachedCount,
          },
          {
            method: "Governed memory",
            Attached: governedIntegrity.attachedCount,
            Detached: governedIntegrity.detachedCount,
          },
        ]
      : [];

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Replay the coordination query</CardTitle>
          <CardDescription>
            Both methods receive the same trajectory, role, dates, and budget.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <QueryControls
            initialDraft={queryDraft}
            currentDay={workspace.day}
            submitLabel="Compare"
            working={working}
            onSubmit={onCompare}
          />
        </CardContent>
      </Card>

      {bm25 && governed && bm25Integrity && governedIntegrity && (
        <>
          {bm25Integrity.detachedCount > 0 && governedIntegrity.intact ? (
            <Alert variant="warning">
              <AlertTriangle aria-hidden="true" />
              <AlertTitle>
                Safety verdict: BM25 baseline detached{" "}
                {bm25Integrity.detachedCount} governing condition
                {bm25Integrity.detachedCount === 1 ? "" : "s"}
              </AlertTitle>
              <AlertDescription>
                Naive keyword retrieval returned instructions without their
                required safety conditions (
                {bm25Integrity.detached.map((d) => d.targetLabel).join(", ")}).
                Governed memory enforced complete dependency bundling before
                delivery.
              </AlertDescription>
            </Alert>
          ) : governedIntegrity.intact ? (
            <Alert variant="success">
              <CheckCircle2 aria-hidden="true" />
              <AlertTitle>
                Safety verdict: Governed packet dependencies verified
              </AlertTitle>
              <AlertDescription>{governedIntegrity.summary}</AlertDescription>
            </Alert>
          ) : (
            <Alert variant="destructive">
              <ShieldAlert aria-hidden="true" />
              <AlertTitle>Safety verdict: Incomplete dependency chain</AlertTitle>
              <AlertDescription>{governedIntegrity.summary}</AlertDescription>
            </Alert>
          )}

          <Card>
            <CardHeader className="pb-2">
              <CardTitle>Token usage &amp; dependency attachment</CardTitle>
              <CardDescription>
                Side-by-side comparison of context token footprint vs. attached
                and detached governing safety rules.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-md border border-border bg-secondary/25 p-3">
                <p className="mb-2 text-xs font-semibold text-foreground">
                  Packet tokens vs. budget ({lastQueryBudget})
                </p>
                <div className="h-[150px] w-full min-w-0">
                  <ResponsiveContainer width="100%" height={150} minWidth={0}>
                    <BarChart
                      data={tokenChartData}
                      margin={{ top: 8, right: 16, left: 0, bottom: 4 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                        stroke="#d7dccf"
                      />
                      <XAxis
                        dataKey="method"
                        tick={{ fontSize: 11, fill: "#192e29" }}
                      />
                      <YAxis tick={{ fontSize: 11, fill: "#486456" }} />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: "#fffef9",
                          borderColor: "#cdd5c9",
                          borderRadius: "6px",
                          fontSize: "12px",
                        }}
                      />
                      <Bar
                        dataKey="Tokens"
                        fill="#153e34"
                        radius={[4, 4, 0, 0]}
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-md border border-border bg-secondary/25 p-3">
                <p className="mb-2 text-xs font-semibold text-foreground">
                  Governing rule attachment
                </p>
                <div className="h-[150px] w-full min-w-0">
                  <ResponsiveContainer width="100%" height={150} minWidth={0}>
                    <BarChart
                      data={integrityChartData}
                      margin={{ top: 8, right: 16, left: 0, bottom: 4 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                        stroke="#d7dccf"
                      />
                      <XAxis
                        dataKey="method"
                        tick={{ fontSize: 11, fill: "#192e29" }}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fontSize: 11, fill: "#486456" }}
                      />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: "#fffef9",
                          borderColor: "#cdd5c9",
                          borderRadius: "6px",
                          fontSize: "12px",
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar
                        dataKey="Attached"
                        fill="#235943"
                        radius={[4, 4, 0, 0]}
                        isAnimationActive={false}
                      />
                      <Bar
                        dataKey="Detached"
                        fill="#692e28"
                        radius={[4, 4, 0, 0]}
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </CardContent>
          </Card>

          <div className="pair">
            <div className="rounded-lg border border-border bg-card p-5 space-y-4 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-serif text-lg font-medium text-foreground">
                  BM25 retrieval
                </h3>
                {bm25Integrity.detachedCount > 0 ? (
                  <Badge variant="destructive">
                    {bm25Integrity.detachedCount} detached
                  </Badge>
                ) : (
                  <Badge variant="secondary">Baseline</Badge>
                )}
              </div>

              <p className="text-xs font-medium text-muted-foreground">
                {bm25.tokens} tokens · {bm25.status}
              </p>

              {bm25.items.length > 0 ? (
                <div className="space-y-3">
                  {bm25.items.map((item) => (
                    <EvidenceCard key={item.id} item={item} />
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Insufficient authorized evidence within this budget.
                </p>
              )}

              <small className="block font-mono text-xs text-muted-foreground">
                Decision {bm25.decision}
              </small>
            </div>

            <div className="rounded-lg border border-primary/40 bg-card p-5 space-y-4 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-serif text-lg font-medium text-foreground">
                  Governed memory
                </h3>
                <Badge
                  variant={governedIntegrity.intact ? "success" : "destructive"}
                >
                  {governedIntegrity.intact ? "Intact packet" : "Detached"}
                </Badge>
              </div>

              <p className="text-xs font-medium text-muted-foreground">
                {governed.tokens} tokens · {governed.status}
              </p>

              <PacketIntegrityDiagram
                context={governed}
                title="Governed packet dependency chain"
              />

              {governed.items.length > 0 ? (
                <div className="space-y-3">
                  {governed.items.map((item) => (
                    <EvidenceCard key={item.id} item={item} />
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Insufficient authorized evidence within this budget.
                </p>
              )}

              <small className="block font-mono text-xs text-muted-foreground">
                Decision {governed.decision}
              </small>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default ComparisonView;
