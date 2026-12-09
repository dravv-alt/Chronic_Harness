import { type FormEvent, useEffect, useState } from "react";
import { GitCompareArrows, RotateCcw, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { BitemporalAxisBar } from "@/components/visuals/VisualWidgets";
import type { QueryDraft } from "@/types";

export interface QueryControlsProps {
  initialDraft: QueryDraft;
  currentDay: number;
  submitLabel: "Query memory" | "Compare";
  working?: boolean;
  showBitemporalBar?: boolean;
  onSubmit: (draft: QueryDraft) => void;
}

export function QueryControls({
  initialDraft,
  currentDay,
  submitLabel,
  working = false,
  showBitemporalBar = true,
  onSubmit,
}: QueryControlsProps) {
  const [text, setText] = useState(initialDraft.text);
  const [effective, setEffective] = useState(initialDraft.effective);
  const [known, setKnown] = useState(initialDraft.known);
  const [budget, setBudget] = useState(initialDraft.budget);

  useEffect(() => {
    setText(initialDraft.text);
    setEffective(initialDraft.effective);
    setKnown(initialDraft.known);
    setBudget(initialDraft.budget);
  }, [
    initialDraft.text,
    initialDraft.effective,
    initialDraft.known,
    initialDraft.budget,
  ]);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSubmit({
      text,
      effective,
      known,
      budget,
    });
  }

  function resetToCurrentDay() {
    setEffective(currentDay);
    setKnown(currentDay);
  }

  const isAtCurrentDay = effective === currentDay && known === currentDay;

  return (
    <div className="space-y-4">
      <form className="space-y-4" onSubmit={handleSubmit}>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12 md:items-start">
          <div className="space-y-1.5 md:col-span-5">
            <label
              htmlFor="query-topic-input"
              className="block text-xs font-semibold text-foreground"
            >
              Question or topic
            </label>
            <Input
              id="query-topic-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              required
              placeholder="e.g. Revised check-in schedule six-week interval"
            />
            <p className="text-[11px] leading-snug text-muted-foreground">
              Matches active care instructions and attached safety rules.
            </p>
          </div>

          <div className="space-y-1.5 md:col-span-2">
            <label
              htmlFor="query-effective-input"
              className="block text-xs font-semibold text-foreground"
            >
              Effective day
            </label>
            <Input
              id="query-effective-input"
              type="number"
              min={0}
              max={currentDay}
              value={effective}
              onChange={(e) => setEffective(Number(e.target.value))}
            />
            <p className="text-[11px] leading-snug text-muted-foreground">
              Clinical validity cutoff.
            </p>
          </div>

          <div className="space-y-1.5 md:col-span-2">
            <label
              htmlFor="query-known-input"
              className="block text-xs font-semibold text-foreground"
            >
              Known by day
            </label>
            <Input
              id="query-known-input"
              type="number"
              min={0}
              max={currentDay}
              value={known}
              onChange={(e) => setKnown(Number(e.target.value))}
            />
            <p className="text-[11px] leading-snug text-muted-foreground">
              Knowledge rollback cutoff.
            </p>
          </div>

          <div className="space-y-1.5 md:col-span-3">
            <label
              htmlFor="query-budget-input"
              className="block text-xs font-semibold text-foreground"
            >
              Token budget
            </label>
            <Input
              id="query-budget-input"
              type="number"
              min={1}
              max={32768}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
            />
            <p className="text-[11px] leading-snug text-muted-foreground">
              Max tokens before withholding incomplete bundles.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={resetToCurrentDay}
            disabled={working || isAtCurrentDay}
          >
            <RotateCcw className="size-3.5" aria-hidden="true" />
            Current day
          </Button>

          <Button type="submit" disabled={working}>
            {submitLabel === "Compare" ? (
              <GitCompareArrows className="size-4" aria-hidden="true" />
            ) : (
              <Search className="size-4" aria-hidden="true" />
            )}
            {submitLabel}
          </Button>
        </div>
      </form>

      {showBitemporalBar && (
        <BitemporalAxisBar
          effective={effective}
          known={known}
          currentDay={currentDay}
        />
      )}
    </div>
  );
}
