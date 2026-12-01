/** Onboarding is shown once per account on this browser; keys are namespaced by account and version. */
const key = (userId: string) => `devsim-onboarded:v1:${userId}`;

export function hasOnboarded(userId: string): boolean {
  try {
    return localStorage.getItem(key(userId)) === "1";
  } catch {
    return true; // without storage, never trap someone in onboarding
  }
}

export function markOnboarded(userId: string): void {
  try {
    localStorage.setItem(key(userId), "1");
  } catch {
    /* ignore */
  }
}
