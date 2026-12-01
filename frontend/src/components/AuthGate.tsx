"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getStoredToken } from "@/lib/api";

/** Pages anyone can open without an account: the login/signup page,
 *  the how-it-works tour, and the profile setup page (new signups
 *  land there right after registering). Every other page sends a
 *  visitor without a login token to /auth first, so one user's data
 *  is never shown to another person. */
const PUBLIC_PATHS = ["/auth", "/demo", "/setup"];

export default function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  // Derived during render (not set in an effect): a stored token, or
  // a public page, means the page may show. Otherwise the effect
  // below sends the visitor to /auth and nothing renders meanwhile.
  const allowed = getStoredToken() !== null || PUBLIC_PATHS.includes(pathname);

  useEffect(() => {
    if (!allowed) router.replace("/auth");
  }, [allowed, router]);

  if (!allowed) return null;
  return <>{children}</>;
}
