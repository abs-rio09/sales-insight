"use client";

import Link from "next/link";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { useRef, useState, type FormEvent } from "react";

const localUrls = new Set(["http://127.0.0.1:54321", "http://localhost:54321"]);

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

export function LocalAuthForm({ mode }: { mode: "login" | "signup" }) {
  const client = useRef<SupabaseClient | null>(null);
  const [busy, setBusy] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [message, setMessage] = useState("");
  const config = localConfig();
  const signup = mode === "signup";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!config || busy || signedIn) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const email = String(values.get("email") ?? "").trim();
    const password = String(values.get("password") ?? "");
    setBusy(true);
    setMessage("");
    try {
      client.current ??= createClient(config.url, config.key, {
        auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false, flowType: "pkce" },
      });
      if (signup) {
        const { error } = await client.current.auth.signUp({ email, password });
        if (error) throw new Error("signup failed");
        // No persistent session and no automatic redirect/session exchange in this slice.
        client.current = null;
        setMessage("Signup request submitted. Check the local email inbox for confirmation, then return to sign in.");
      } else {
        const { data, error } = await client.current.auth.signInWithPassword({ email, password });
        if (error || !data.session) throw new Error("login failed");
        setSignedIn(true);
        setMessage("Signed in for this page only. Workspace integration is not enabled here yet.");
      }
    } catch {
      client.current = null;
      setMessage("Authentication could not be completed. Check your local credentials and try again.");
    } finally {
      form.reset();
      setBusy(false);
    }
  }

  async function signOut() {
    if (!client.current || busy) return;
    setBusy(true);
    let confirmed = false;
    try {
      const { error } = await client.current.auth.signOut({ scope: "local" });
      confirmed = !error;
    } catch {
      // Always discard the in-memory client; do not claim provider revocation.
    } finally {
      client.current = null;
      setSignedIn(false);
      setBusy(false);
      setMessage(confirmed ? "Signed out of this page." : "Local session cleared; provider sign-out was not confirmed.");
    }
  }

  return (
    <section className="mx-auto max-w-lg space-y-5 rounded-xl border border-border bg-white p-6">
      <h1 className="text-2xl font-bold">{signup ? "Create a local test account" : "Sign in to local Auth"}</h1>
      <p>Development preview only. Use synthetic email and password credentials, never real customer or business data.</p>
      <p lang="bn">শুধু স্থানীয় পরীক্ষামূলক অ্যাকাউন্ট ব্যবহার করুন। বাস্তব গ্রাহকের তথ্য দেবেন না।</p>
      {!config ? <p role="note">Local Supabase Auth is not configured. Authentication is disabled.</p> : signedIn ? (
        <button className="rounded-md border p-3 font-semibold" disabled={busy} onClick={signOut}>Sign out</button>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <fieldset disabled={busy} className="space-y-4">
            <label className="block">Email<input className="mt-1 block w-full rounded border p-2" name="email" type="email" required maxLength={254} autoComplete="email" /></label>
            <label className="block">Password<input className="mt-1 block w-full rounded border p-2" name="password" type="password" required minLength={signup ? 8 : 1} maxLength={128} autoComplete={signup ? "new-password" : "current-password"} /></label>
            <button className="rounded-md border p-3 font-semibold" type="submit">{busy ? "Working…" : signup ? "Sign up" : "Sign in"}</button>
          </fieldset>
        </form>
      )}
      <p role="status" aria-live="polite">{message}</p>
      <Link className="underline" href={signup ? "/login" : "/signup"}>{signup ? "Return to sign in" : "Create a test account"}</Link>
    </section>
  );
}
