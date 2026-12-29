export async function api<T>(
  path: string,
  data?: object,
  method = data ? "POST" : "GET",
): Promise<T> {
  const raw = data instanceof File;
  const res = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": raw ? data.type : "application/json" },
    body: raw ? data : data ? JSON.stringify(data) : undefined,
    signal: AbortSignal.timeout(35000),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(
      body?.error?.message || "Request failed. Please try again.",
    );
  }
  return res.status === 204 ? (undefined as T) : res.json();
}
