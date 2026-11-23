import { can, clearSession, getSession, saveSession, type Session } from "../src/lib/auth";

const session = (role: Session["user"]["role"], minutes = 60): Session => ({
  access_token: "token",
  expires_at: new Date(Date.now() + minutes * 60_000).toISOString(),
  user: { id: 1, email: `${role}@test.example`, full_name: "Test", role },
});

beforeEach(() => localStorage.clear());

describe("session storage", () => {
  it("returns a saved session until it expires", () => {
    saveSession(session("sales"));
    expect(getSession()?.user.role).toBe("sales");
  });

  it("treats an expired token as signed out", () => {
    saveSession(session("admin", -1));
    expect(getSession()).toBeNull();
  });

  it("survives corrupted storage", () => {
    localStorage.setItem("vqe_session", "{not json");
    expect(getSession()).toBeNull();
  });

  it("clears the session on logout", () => {
    saveSession(session("admin"));
    clearSession();
    expect(getSession()).toBeNull();
  });
});

describe("can()", () => {
  const user = (role: Session["user"]["role"]) => session(role).user;

  it.each([
    ["admin", true, true, true],
    ["procurement", true, false, false],
    ["executive", false, true, false],
    ["sales", false, false, false],
  ] as const)("%s: write=%s approve=%s manageUsers=%s", (role, write, approve, manage) => {
    expect(can(user(role), "write")).toBe(write);
    expect(can(user(role), "approve")).toBe(approve);
    expect(can(user(role), "manageUsers")).toBe(manage);
  });

  it("denies everything when signed out", () => {
    expect(can(null, "write")).toBe(false);
  });
});
