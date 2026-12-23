// Function-to-function authentication for functions deployed with --no-verify-jwt.
// Fail closed: an unset or blank secret authorizes nobody.
export function isInternalCaller(req: Request, secret: string): boolean {
  const supplied = req.headers.get('x-notify-secret') ?? ''
  if (!secret.trim() || supplied.length !== secret.length) return false
  let diff = 0
  for (let i = 0; i < secret.length; i++) diff |= secret.charCodeAt(i) ^ supplied.charCodeAt(i)
  return diff === 0
}
