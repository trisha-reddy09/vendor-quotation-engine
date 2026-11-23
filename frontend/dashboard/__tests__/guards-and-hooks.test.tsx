import "@testing-library/jest-dom";
import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import AuthGuard from "../components/AuthGuard";
import Navbar from "../components/Navbar";
import { useApi } from "../src/lib/useApi";
import { saveSession, type Session } from "../src/lib/auth";

const replace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace }),
  usePathname: () => "/vendors",
}));

const signIn = (role: Session["user"]["role"]) =>
  saveSession({
    access_token: "t",
    expires_at: new Date(Date.now() + 3_600_000).toISOString(),
    user: { id: 1, email: `${role}@test.example`, full_name: `Test ${role}`, role },
  });

const tenantResponse = (features: Record<string, boolean>) => ({
  ok: true,
  status: 200,
  json: () => Promise.resolve({ name: "Acme", status: "active", plan: { name: "Enterprise", features } }),
});

beforeEach(() => {
  localStorage.clear();
  replace.mockReset();
});

describe("AuthGuard", () => {
  it("redirects to /login and renders nothing when signed out", async () => {
    render(<AuthGuard><p>secret page</p></AuthGuard>);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/login"));
    expect(screen.queryByText("secret page")).not.toBeInTheDocument();
  });

  it("renders the page for a signed-in user", () => {
    signIn("sales");
    render(<AuthGuard><p>secret page</p></AuthGuard>);
    expect(screen.getByText("secret page")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });
});

describe("Navbar", () => {
  it("shows a sales user only the read-only pages", async () => {
    signIn("sales");
    global.fetch = jest.fn().mockResolvedValue(tenantResponse({ ai_extraction: true, analytics: true, erp_export: true }));
    render(<Navbar />);
    expect(await screen.findByText("Acme")).toBeInTheDocument();
    expect(screen.getByText("Vendor Rankings")).toBeInTheDocument();
    expect(screen.queryByText("AI PDF Extraction")).not.toBeInTheDocument(); // needs a write role
    expect(screen.queryByText("Users")).not.toBeInTheDocument();             // admin only
    expect(screen.getByText("Analytics")).toBeInTheDocument();               // plan feature, any role
  });

  it("hides pages the subscription plan does not include", async () => {
    signIn("admin");
    global.fetch = jest.fn().mockResolvedValue(tenantResponse({ ai_extraction: false, analytics: false, erp_export: false }));
    render(<Navbar />);
    expect(await screen.findByText("Users")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("Enterprise")).toBeInTheDocument());
    expect(screen.queryByText("AI PDF Extraction")).not.toBeInTheDocument();
    expect(screen.queryByText("Analytics")).not.toBeInTheDocument();
  });
});

describe("useApi", () => {
  it("goes from loading to data, and reload() fetches again", async () => {
    let n = 0;
    const loader = jest.fn(() => Promise.resolve(++n));
    const { result } = renderHook(() => useApi(loader));
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.data).toBe(1));
    act(() => result.current.reload());
    await waitFor(() => expect(result.current.data).toBe(2));
    expect(loader).toHaveBeenCalledTimes(2);
  });

  it("keeps the error message when the loader fails", async () => {
    const loader = () => Promise.reject(new Error("Cannot reach the API"));
    const { result } = renderHook(() => useApi(loader));
    await waitFor(() => expect(result.current.error).toBe("Cannot reach the API"));
    expect(result.current.loading).toBe(false);
  });
});
