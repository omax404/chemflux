/** Minimal fetch wrapper. Every failure from the API is structured:
 *  {error, code, hint} — surfaced verbatim to the UI. */
export async function api(url, payload) {
  const options = payload === undefined
    ? {}
    : { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload) };
  let response;
  try {
    response = await fetch(url, options);
  } catch (err) {
    throw { error: "network error", code: "NETWORK", hint: String(err) };
  }
  const body = await response.json().catch(() => ({
    error: "non-JSON response", code: "INTERNAL", hint: `HTTP ${response.status}`,
  }));
  if (!response.ok) throw body;
  return body;
}
