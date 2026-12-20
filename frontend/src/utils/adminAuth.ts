/** Per-request admin Authorization header. Never persist the token. */

export function adminAuthHeaders(token: string): { Authorization: string } {
  return { Authorization: `Bearer ${token.trim()}` }
}
