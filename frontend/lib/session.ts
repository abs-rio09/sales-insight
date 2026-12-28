"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { useSyncExternalStore } from "react";

// One in-memory client for the tab. Nothing is written to browser storage, so a full
// page reload signs the user out; client-side navigation keeps the session.
const localUrls = new Set(["http://127.0.0.1:54321", "http://localhost:54321"]);
const listeners = new Set<() => void>();
let client: SupabaseClient | null = null;
let signedIn = false;

function isPublicKey(key: string): boolean {
  if (key.length > 4096) return false;
  if (/^sb_publishable_[A-Za-z0-9_-]+$/.test(key)) return true;
  // Legacy local anon JWT: this is only a configuration guard, not authentication.
  try {
    const parts = key.split(".");
    if (parts.length !== 3) return false;
    const claims: unknown = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof claims === "object" && claims !== null && "role" in claims && claims.role === "anon";
  } catch {
    return false;
  }
}

function localConfig() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ?? "";
  return localUrls.has(url) && isPublicKey(key) ? { url, key } : null;
}

export function isAuthConfigured(): boolean {
  return localConfig() !== null;
}

function connect(): SupabaseClient {
  const config = localConfig();
  if (!config) throw new Error("Authentication is not configured");
  client ??= createClient(config.url, config.key, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false, flowType: "pkce" },
  });
  return client;
}

function setSignedIn(value: boolean) {
  signedIn = value;
  if (!value) client = null;
  listeners.forEach((notify) => notify());
}

export async function signIn(email: string, password: string): Promise<void> {
  try {
    const { data, error } = await connect().auth.signInWithPassword({ email, password });
    if (error || !data.session) throw new Error("login failed");
    setSignedIn(true);
  } catch {
    setSignedIn(false);
    throw new Error("login failed");
  }
}

export async function signUp(email: string, password: string): Promise<void> {
  try {
    const { error } = await connect().auth.signUp({ email, password });
    if (error) throw new Error("signup failed");
  } catch {
    throw new Error("signup failed");
  } finally {
    setSignedIn(false); // Email confirmation comes first; never keep a signup session.
  }
}

/** Always clears the local session. Returns whether the provider confirmed the sign-out. */
export async function signOut(): Promise<boolean> {
  try {
    const { error } = await connect().auth.signOut({ scope: "local" });
    return !error;
  } catch {
    return false;
  } finally {
    setSignedIn(false);
  }
}

/** Drops a session the API no longer accepts. */
export function forgetSession(): void {
  setSignedIn(false);
}

/** The SDK refreshes an expired access token here when the refresh token is still valid. */
export async function accessToken(): Promise<string | null> {
  if (!client || !signedIn) return null;
  const { data, error } = await client.auth.getSession();
  return error ? null : (data.session?.access_token ?? null);
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

export function useSignedIn(): boolean {
  return useSyncExternalStore(subscribe, () => signedIn, () => false);
}
