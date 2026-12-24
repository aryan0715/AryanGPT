export const headers = { "X-Aryan": "1", "Content-Type": "application/json" };
export async function api(path, body, method = body ? "POST" : "GET") {
  const r = await fetch("/api/" + path, {
    method,
    headers,
    body: JSON.stringify(body),
  });
  if (!r.ok) throw Error(detail(await r.json()));
  return r.json();
}
export function detail(x) {
  return typeof x.detail === "string"
    ? x.detail
    : x.detail?.[0]?.msg || "Request failed";
}
