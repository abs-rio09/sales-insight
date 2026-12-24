import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LocalAuthForm } from "@/components/local-auth-form";
import { forgetSession } from "@/lib/session";

const auth = vi.hoisted(() => ({
  signInWithPassword: vi.fn(),
  signUp: vi.fn(),
  signOut: vi.fn(),
}));
const makeClient = vi.hoisted(() => vi.fn());
const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@supabase/supabase-js", () => ({ createClient: makeClient }));

beforeEach(() => {
  vi.clearAllMocks();
  forgetSession();
  makeClient.mockReturnValue({ auth });
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://127.0.0.1:54321");
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "sb_publishable_synthetic_fixture");
});

function submit(name: "Sign in" | "Sign up") {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "synthetic@example.test" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "test-password" } });
  fireEvent.click(screen.getByRole("button", { name }));
}

describe("local Auth form", () => {
  it("disables authentication with missing or nonlocal configuration", () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://external.invalid");
    render(<LocalAuthForm mode="login" />);
    expect(screen.getByRole("note")).toHaveTextContent("Authentication is disabled");
    expect(screen.queryByLabelText("Email")).not.toBeInTheDocument();
    expect(makeClient).not.toHaveBeenCalled();
  });

  it("refuses a secret key even for a local URL", () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "sb_secret_synthetic");
    render(<LocalAuthForm mode="signup" />);
    expect(screen.getByRole("note")).toHaveTextContent("Authentication is disabled");
    expect(makeClient).not.toHaveBeenCalled();
  });

  it("signs in with in-memory SDK configuration and clears the local session", async () => {
    auth.signInWithPassword.mockResolvedValue({ data: { session: {} }, error: null });
    auth.signOut.mockResolvedValue({ error: null });
    render(<LocalAuthForm mode="login" />);
    submit("Sign in");
    await screen.findByText(/Reloading the page signs you out/);
    expect(makeClient).toHaveBeenCalledWith("http://127.0.0.1:54321", "sb_publishable_synthetic_fixture", {
      auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false, flowType: "pkce" },
    });
    expect(auth.signInWithPassword).toHaveBeenCalledWith({ email: "synthetic@example.test", password: "test-password" });
    expect(push).toHaveBeenCalledWith("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await screen.findByText("Signed out of this page.");
    expect(auth.signOut).toHaveBeenCalledWith({ scope: "local" });
  });

  it("requests signup without claiming email verification", async () => {
    auth.signUp.mockResolvedValue({ data: { session: null }, error: null });
    render(<LocalAuthForm mode="signup" />);
    submit("Sign up");
    await screen.findByText(/Check the local email inbox for confirmation/);
    expect(auth.signUp).toHaveBeenCalledWith({ email: "synthetic@example.test", password: "test-password" });
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
  });

  it("sanitizes provider failures and clears the password", async () => {
    auth.signInWithPassword.mockResolvedValue({ data: { session: null }, error: { message: "private-provider-detail" } });
    render(<LocalAuthForm mode="login" />);
    submit("Sign in");
    await screen.findByText(/Authentication could not be completed/);
    expect(screen.queryByText("private-provider-detail")).not.toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByLabelText("Password")).toHaveValue(""));
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("does not claim provider sign-out when it fails", async () => {
    auth.signInWithPassword.mockResolvedValue({ data: { session: {} }, error: null });
    auth.signOut.mockRejectedValue(new Error("private-provider-detail"));
    render(<LocalAuthForm mode="login" />);
    submit("Sign in");
    await screen.findByText(/Reloading the page signs you out/);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await screen.findByText("Local session cleared; provider sign-out was not confirmed.");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });
});
