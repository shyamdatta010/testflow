import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../app/AuthContext";
import { AppShell } from "../components/layout/AppShell";
import { NotificationProvider } from "../components/ui";
import { AiTestGeneratorPage } from "../features/ai-generator/AiTestGeneratorPage";
import { ApiTestingPage } from "../features/api-testing/ApiTestingPage";
import { WebAutomationPage } from "../features/web-automation/WebAutomationPage";

const MOCK_VIEWER = {
  id: "u-viewer-1",
  email: "viewer@demo.testflow.org",
  full_name: "Meera Patel (Demo Viewer)",
  role: "viewer" as const,
  is_active: true,
  created_at: "2026-12-23T00:00:00Z",
  updated_at: "2026-12-23T00:00:00Z",
};

function mockViewerSession() {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/auth/refresh")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              access_token: "viewer-jwt",
              token_type: "bearer",
              expires_at: "2099-01-01T00:00:00Z",
              user: MOCK_VIEWER,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/projects")) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [], total: 0, page: 1, page_size: 4 }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({}), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }),
  );
}

afterEach(() => vi.restoreAllMocks());

describe("Read-only Viewer Role UI (QA-BUG-006)", () => {
  it("hides mutating CTAs and restricted tabs in AppShell for Viewers", async () => {
    mockViewerSession();
    render(
      <NotificationProvider>
        <AuthProvider>
          <MemoryRouter>
            <AppShell>
              <div>content</div>
            </AppShell>
          </MemoryRouter>
        </AuthProvider>
      </NotificationProvider>,
    );

    expect(await screen.findByText("Read-Only Viewer Mode")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New Run" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New AI Session" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "API" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Web" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open AI Generator" })).not.toBeInTheDocument();
  });

  it("renders ForbiddenState on API Testing, Web Automation, and AI Generator for Viewers", async () => {
    mockViewerSession();
    const { unmount } = render(
      <NotificationProvider>
        <AuthProvider>
          <MemoryRouter>
            <ApiTestingPage />
          </MemoryRouter>
        </AuthProvider>
      </NotificationProvider>,
    );
    expect(await screen.findByText("API Testing Studio Restricted (403)")).toBeInTheDocument();
    unmount();

    const w = render(
      <NotificationProvider>
        <AuthProvider>
          <MemoryRouter>
            <WebAutomationPage />
          </MemoryRouter>
        </AuthProvider>
      </NotificationProvider>,
    );
    expect(await screen.findByText("Web Automation Builder Restricted (403)")).toBeInTheDocument();
    w.unmount();

    render(
      <NotificationProvider>
        <AuthProvider>
          <MemoryRouter>
            <AiTestGeneratorPage
              health={{
                live: null,
                ready: null,
                error: null,
                checkedAt: null,
                liveLatencyMs: null,
                readyLatencyMs: null,
              }}
            />
          </MemoryRouter>
        </AuthProvider>
      </NotificationProvider>,
    );
    expect(await screen.findByText("AI Test Case Generator Restricted (403)")).toBeInTheDocument();
  });
});
