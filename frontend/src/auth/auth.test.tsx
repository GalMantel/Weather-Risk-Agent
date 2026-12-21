import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { tokenStore } from "../api/client";
import { LoginPage } from "../pages/LoginPage";
import { ThemeProvider } from "../theme/ThemeProvider";
import { AuthProvider } from "./AuthContext";
import { RequireAdmin } from "./guards";

function signIn(role: "user" | "admin") {
  tokenStore.set("t");
  localStorage.setItem("wra-user", JSON.stringify({ username: role === "admin" ? "admin" : "analyst", role, display_name: "X" }));
}

function renderAt(path: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<div>home page</div>} />
            <Route path="/admin/finops" element={<RequireAdmin><div>finops page</div></RequireAdmin>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));

describe("auth guards and login", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("fetch", vi.fn((url: string) =>
      url.includes("/api/auth/me") ? json(200, JSON.parse(localStorage.getItem("wra-user") ?? "null")) : json(404, {})));
  });
  afterEach(() => vi.unstubAllGlobals());

  it("redirects anonymous users to the login page", () => {
    renderAt("/admin/finops");
    expect(screen.getByText("Welcome back")).toBeInTheDocument();
  });

  it("keeps analysts out of admin pages", () => {
    signIn("user");
    renderAt("/admin/finops");
    expect(screen.getByText("home page")).toBeInTheDocument();
    expect(screen.queryByText("finops page")).toBeNull();
  });

  it("lets admins into admin pages", () => {
    signIn("admin");
    renderAt("/admin/finops");
    expect(screen.getByText("finops page")).toBeInTheDocument();
  });

  it("shows an inline error for a wrong password", async () => {
    vi.stubGlobal("fetch", vi.fn(() => json(401, { error: { code: "invalid_credentials", message: "bad" } })));
    renderAt("/login");
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "admin" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "nope" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password.");
    expect(tokenStore.get()).toBeNull();
  });

  it("signs in and returns to the requested page", async () => {
    vi.stubGlobal("fetch", vi.fn(() => json(200, { token: "tok", user: { username: "admin", role: "admin", display_name: "Administrator" } })));
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={[{ pathname: "/login", state: { from: "/admin/finops" } }]}>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/admin/finops" element={<RequireAdmin><div>finops page</div></RequireAdmin>} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </ThemeProvider>,
    );
    fireEvent.click(screen.getByText("Admin"));
    await waitFor(() => expect(screen.getByText("finops page")).toBeInTheDocument());
    expect(tokenStore.get()).toBe("tok");
  });
});
