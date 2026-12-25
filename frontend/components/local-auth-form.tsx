"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { isAuthConfigured, signIn, signOut, signUp, useSignedIn } from "@/lib/session";

export function LocalAuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const signedIn = useSignedIn();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const configured = isAuthConfigured();
  const signup = mode === "signup";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!configured || busy || signedIn) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const email = String(values.get("email") ?? "").trim();
    const password = String(values.get("password") ?? "");
    setBusy(true);
    setMessage("");
    try {
      if (signup) {
        await signUp(email, password);
        setMessage("Signup request submitted. Return to sign in. If sign-in is refused, check the email inbox for confirmation first.");
      } else {
        await signIn(email, password);
        setMessage("Signed in. Reloading the page signs you out.");
        router.push("/dashboard");
      }
    } catch {
      setMessage("Authentication could not be completed. Check your local credentials and try again.");
    } finally {
      form.reset();
      setBusy(false);
    }
  }

  async function leave() {
    if (busy) return;
    setBusy(true);
    const confirmed = await signOut();
    setBusy(false);
    setMessage(confirmed ? "Signed out of this page." : "Local session cleared; provider sign-out was not confirmed.");
  }

  return (
    <section className="mx-auto max-w-lg space-y-5 rounded-xl border border-border bg-white p-6">
      <h1 className="text-2xl font-bold">{signup ? "Create a local test account" : "Sign in to local Auth"}</h1>
      <p>Development preview only. Use synthetic email and password credentials, never real customer or business data.</p>
      <p lang="bn">শুধু স্থানীয় পরীক্ষামূলক অ্যাকাউন্ট ব্যবহার করুন। বাস্তব গ্রাহকের তথ্য দেবেন না।</p>
      {!configured ? <p role="note">Local Supabase Auth is not configured. Authentication is disabled.</p> : signedIn ? (
        <button className="rounded-md border p-3 font-semibold" disabled={busy} onClick={leave}>Sign out</button>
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
