import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ErrorBox, Loading } from "../components/StatusMessage";
import LoginPage from "../app/login/page";

const push = jest.fn();
jest.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: jest.fn() }) }));

describe("StatusMessage", () => {
  it("shows a loading message", () => {
    render(<Loading label="Scoring quotations..." />);
    expect(screen.getByText("Scoring quotations...")).toBeInTheDocument();
  });

  it("shows the error and calls retry", () => {
    const retry = jest.fn();
    render(<ErrorBox message="API down" onRetry={retry} />);
    expect(screen.getByText("API down")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Try again"));
    expect(retry).toHaveBeenCalledTimes(1);
  });
});

describe("LoginPage", () => {
  beforeEach(() => {
    localStorage.clear();
    push.mockReset();
  });

  it("asks for both fields before calling the API", () => {
    global.fetch = jest.fn();
    render(<LoginPage />);
    fireEvent.click(screen.getByRole("button", { name: "Login" }));
    expect(screen.getByText("Please enter email and password")).toBeInTheDocument();
    expect(global.fetch).not.toHaveBeenCalled();
  });

  it("stores the session and opens the dashboard on success", async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          access_token: "t",
          expires_at: new Date(Date.now() + 3_600_000).toISOString(),
          user: { id: 2, email: "sales@test.example", full_name: "S", role: "sales" },
        }),
    });
    render(<LoginPage />);
    fireEvent.change(screen.getByPlaceholderText("Email"), { target: { value: "sales@test.example" } });
    fireEvent.change(screen.getByPlaceholderText("Password"), { target: { value: "secret-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Login" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    const [, options] = (global.fetch as jest.Mock).mock.calls[0];
    expect(options.body).toBe("username=sales%40test.example&password=secret-password");
    expect(JSON.parse(localStorage.getItem("vqe_session")!).user.role).toBe("sales");
  });

  it("shows the API's error on a wrong password", async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: () => Promise.resolve({ detail: { message: "Incorrect email or password" } }),
    });
    render(<LoginPage />);
    fireEvent.change(screen.getByPlaceholderText("Email"), { target: { value: "x@test.example" } });
    fireEvent.change(screen.getByPlaceholderText("Password"), { target: { value: "wrong" } });
    fireEvent.click(screen.getByRole("button", { name: "Login" }));
    expect(await screen.findByText("Incorrect email or password")).toBeInTheDocument();
  });
});
