import type { ApiChannel } from "./types";

export type { ApiChannel };

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export class ApiError extends Error {
  readonly status: number;
  readonly decision?: string;

  constructor(message: string, status: number, decision?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.decision = decision;
  }
}

export function isAbortError(error: unknown): boolean {
  if (!error || typeof error !== "object") return false;
  return (error as { name?: string }).name === "AbortError";
}

export function patientApiPath(patient: string, endpoint: string): string {
  const clean = endpoint.replace(/^\/+/, "");
  return `/api/patients/${encodeURIComponent(patient)}/${clean}`;
}

function resolveApiUrl(path: string): string {
  if (path.startsWith("/")) return path;
  if (path.startsWith("api/")) return `/${path}`;
  return `/api/${path}`;
}

function extractErrorDetail(
  data: unknown,
  status: number,
): { message: string; decision?: string } {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail) {
      return { message: detail };
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: unknown };
      if (typeof first?.msg === "string" && first.msg) {
        return { message: first.msg };
      }
    }
    if (detail && typeof detail === "object") {
      const obj = detail as { message?: unknown; decision?: unknown };
      const message =
        typeof obj.message === "string" && obj.message
          ? obj.message
          : "Request rejected";
      const decision =
        typeof obj.decision === "string" ? obj.decision : undefined;
      return { message, decision };
    }
  }
  if (typeof data === "string" && data.trim()) {
    return { message: data.trim() };
  }
  return {
    message: status >= 500 ? `Server error (${status})` : "Request rejected",
  };
}

/**
 * Execute an authenticated HTTP JSON request against the Care Ledger API.
 * Bearer keys are supplied directly per call and stay strictly in memory.
 */
export async function apiRequest<T>(
  path: string,
  key: string,
  method?: HttpMethod,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const resolvedMethod = method ?? (body === undefined ? "GET" : "POST");
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (key) {
    headers.Authorization = `Bearer ${key}`;
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(resolveApiUrl(path), {
    method: resolvedMethod,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });

  const rawText = await res.text();
  let parsed: unknown = undefined;
  if (rawText) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = rawText;
    }
  }

  if (!res.ok) {
    const { message, decision } = extractErrorDetail(parsed, res.status);
    throw new ApiError(message, res.status, decision);
  }

  return parsed as T;
}

export interface RequestHandle {
  readonly channel: ApiChannel;
  readonly generation: number;
  readonly signal: AbortSignal;
  isCurrent: () => boolean;
}

export type CoordinatorResult<T> =
  | { status: "completed"; data: T }
  | { status: "aborted" };

const ALL_CHANNELS: readonly ApiChannel[] = [
  "workspace",
  "query",
  "audit",
  "action",
];

/**
 * Coordinates channel-scoped AbortControllers and monotonic generation counters
 * so stale or cancelled async responses never overwrite newer UI state.
 */
export class RequestCoordinator {
  private readonly controllers = new Map<ApiChannel, AbortController>();
  private readonly generations = new Map<ApiChannel, number>();
  private readonly inFlight = new Map<ApiChannel, number>();

  generation(channel: ApiChannel): number {
    return this.generations.get(channel) ?? 0;
  }

  isCurrent(channel: ApiChannel, generation: number): boolean {
    const current = this.generations.get(channel) ?? 0;
    const ctrl = this.controllers.get(channel);
    return current === generation && !(ctrl?.signal.aborted ?? false);
  }

  isPending(channel?: ApiChannel): boolean {
    if (channel !== undefined) {
      return this.inFlight.has(channel);
    }
    return this.inFlight.size > 0;
  }

  begin(channel: ApiChannel): RequestHandle {
    const prev = this.controllers.get(channel);
    if (prev && !prev.signal.aborted) {
      prev.abort();
    }

    const nextGen = (this.generations.get(channel) ?? 0) + 1;
    this.generations.set(channel, nextGen);

    const controller = new AbortController();
    this.controllers.set(channel, controller);
    this.inFlight.set(channel, nextGen);

    return {
      channel,
      generation: nextGen,
      signal: controller.signal,
      isCurrent: () =>
        this.generations.get(channel) === nextGen && !controller.signal.aborted,
    };
  }

  finish(handle: RequestHandle): void {
    if (this.inFlight.get(handle.channel) === handle.generation) {
      this.inFlight.delete(handle.channel);
    }
    const active = this.controllers.get(handle.channel);
    if (active && active.signal === handle.signal) {
      this.controllers.delete(handle.channel);
    }
  }

  abort(channel: ApiChannel): void {
    const nextGen = (this.generations.get(channel) ?? 0) + 1;
    this.generations.set(channel, nextGen);
    this.inFlight.delete(channel);

    const prev = this.controllers.get(channel);
    this.controllers.delete(channel);
    if (prev && !prev.signal.aborted) {
      prev.abort();
    }
  }

  abortAll(): void {
    for (const channel of ALL_CHANNELS) {
      this.abort(channel);
    }
  }

  async runChecked<T>(
    channel: ApiChannel,
    task: (signal: AbortSignal, isCurrent: () => boolean) => Promise<T>,
  ): Promise<CoordinatorResult<T>> {
    const handle = this.begin(channel);
    try {
      const data = await task(handle.signal, handle.isCurrent);
      if (!handle.isCurrent()) {
        return { status: "aborted" };
      }
      return { status: "completed", data };
    } catch (error) {
      if (
        isAbortError(error) ||
        handle.signal.aborted ||
        !handle.isCurrent()
      ) {
        return { status: "aborted" };
      }
      throw error;
    } finally {
      this.finish(handle);
    }
  }

  async run<T>(
    channel: ApiChannel,
    task: (signal: AbortSignal, isCurrent: () => boolean) => Promise<T>,
  ): Promise<T | undefined> {
    const result = await this.runChecked(channel, task);
    return result.status === "completed" ? result.data : undefined;
  }
}
