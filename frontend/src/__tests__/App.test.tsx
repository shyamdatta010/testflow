import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../app/AuthContext";
import { NotificationProvider, RunsBarChart } from "../components/ui";

beforeEach(() => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    if (url.endsWith("/health/live")) {
      return new Response(
        JSON.stringify({
          status: "ok",
          service: "TestFlow",
          version: "0.1.0",
          environment: "test",
          timestamp: "2026-12-22T08:00:00Z",
        }),
        { status: 200 },
      );
    }
    if (url.endsWith("/auth/login")) {
      return new Response(
        JSON.stringify({
          access_token: "test-jwt",
          token_type: "bearer",
          expires_at: "2026-12-22T09:00:00Z",
          user: {
            id: "u-1",
            email: "alice@testflow.local",
            full_name: "Alice QA",
            role: "tester",
            is_active: true,
            created_at: "2026-12-22T08:00:00Z",
            updated_at: "2026-12-22T08:00:00Z",
          },
        }),
        { status: 200 },
      );
    }
    return new Response(
      JSON.stringify({
        status: "degraded",
        service: "TestFlow",
        version: "0.1.0",
        timestamp: "2026-12-22T08:00:00Z",
        database: { status: "down", detail: "PostgreSQL unavailable." },
        ai_provider: { status: "not_configured", detail: "GEMINI_API_KEY not set." },
      }),
      { status: 503 },
    );
  });
});

afterEach(() => {
  vi.restoreAllMocks();
});

function renderAt(path = "/") {
  window.history.pushState({}, "", path);
  return render(
    <NotificationProvider>
      <AuthProvider>
        <App />
      </AuthProvider>
    </NotificationProvider>,
  );
}

describe("TestFlow frontend & auth integration", () => {
  it("shows honest sign-in gate and live API status on Dashboard when unauthenticated", async () => {
    renderAt("/");
    expect(await screen.findByText("Sign in to view live QA metrics")).toBeInTheDocument();
    expect(screen.getByText("TestFlow")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("API: Online")).toBeInTheDocument();
    });
    expect(screen.getByText("DB: Pending Setup")).toBeInTheDocument();
  });

  it("shows honest sign-in gates on live Analytics, Reports, and Activity Logs pages", async () => {
    renderAt("/analytics");
    expect(await screen.findByText("Sign in to view Analytics")).toBeInTheDocument();
    renderAt("/reports");
    expect(await screen.findByText("Sign in to generate QA reports")).toBeInTheDocument();
    renderAt("/activity-logs");
    expect(await screen.findByText("Sign in to view Activity Logs")).toBeInTheDocument();
  });

  it("shows honest sign-in gate on database-backed Projects page when unauthenticated", async () => {
    renderAt("/projects");
    expect(await screen.findByText("Sign in to manage projects")).toBeInTheDocument();
  });

  it("signs in via /api/v1/auth/login and displays authenticated user in sidebar", async () => {
    renderAt("/login");
    fireEvent.change(await screen.findByLabelText("Email address"), {
      target: { value: "alice@testflow.local" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPass1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByText("Alice QA")).toBeInTheDocument();
    });
  });

  it("shows validation error on Register page for mismatched passwords", async () => {
    renderAt("/register");
    fireEvent.change(await screen.findByLabelText("Full name"), {
      target: { value: "Bob Tester" },
    });
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "bob@testflow.local" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "Different1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Passwords do not match.");
  });

  it("renders RunsBarChart empty state when zero bars exist", () => {
    render(<RunsBarChart data={[]} caption="Runs per day" />);
    expect(screen.getByText(/No test runs recorded yet/i)).toBeInTheDocument();
  });
});
