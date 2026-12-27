// Small settings of this device (theme, last period, …). They live in the browser, not on the server.
/** pref('theme') reads, pref('theme', 'dark') writes, an empty string forgets. Returns the value, '' if there is none. */
export function pref(key, value) {
  try { if (value === undefined) return localStorage.getItem(key) ?? ''; if (value === '') localStorage.removeItem(key); else localStorage.setItem(key, value); } catch { /* private window */ }
  return value ?? '';
}
