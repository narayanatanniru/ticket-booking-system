type PydanticError = { msg: string; loc?: string[] };

export function parseApiError(error: unknown): string | null {
  if (!error || typeof error !== "object" || !("data" in error)) return null;
  const detail = (error as { data: { detail: string | PydanticError[] } }).data?.detail;
  if (!detail) return null;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((e) => e.msg).join("; ");
  return null;
}
