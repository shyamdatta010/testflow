import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NotificationProvider } from "../components/ui";
import { TestCaseExchangeModal } from "../features/test-cases/TestCaseExchangeModal";

afterEach(() => vi.restoreAllMocks());

describe("TestCaseExchangeModal (JSON I/O & Templates)", () => {
  it("previews valid/duplicate/invalid items and commits JSON import", async () => {
    const onImported = vi.fn().mockResolvedValue(undefined);
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/import-json/preview")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              schema_version: "1.0",
              total_in_file: 2,
              valid_count: 1,
              duplicate_count: 1,
              invalid_count: 0,
              warnings: ["[Case #1] Redacted sensitive header(s) at 'request_config.headers'."],
              errors: [],
              items: [
                {
                  index: 1,
                  code: null,
                  title: "Health API check",
                  suite: "API",
                  type: "api",
                  priority: "high",
                  status: "valid",
                  reason: "",
                  warnings: [],
                },
                {
                  index: 2,
                  code: "EXA-TC-001",
                  title: "Existing case",
                  suite: "API",
                  type: "manual",
                  priority: "medium",
                  status: "duplicate",
                  reason: "Duplicate code 'EXA-TC-001'.",
                  warnings: [],
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/import-json")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              schema_version: "1.0",
              atomic: true,
              duplicate_strategy: "skip",
              imported_count: 1,
              skipped_count: 1,
              failed_count: 0,
              warnings: [],
              errors: [],
              created_codes: ["EXA-TC-002"],
              skipped_titles: ["Existing case"],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NotificationProvider>
        <TestCaseExchangeModal
          open={true}
          onClose={() => undefined}
          accessToken="tok"
          projectId="proj-1"
          selectedCaseIds={["case-1"]}
          isViewer={false}
          onImported={onImported}
        />
      </NotificationProvider>,
    );

    expect(screen.getByRole("button", { name: "Export Selected (1)" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "JSON Template" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "CSV Template" })).toBeInTheDocument();

    const fileInput = document.querySelector("input[type='file']") as HTMLInputElement;
    const jsonPayload = JSON.stringify({
      schema_version: "1.0",
      test_cases: [{ title: "Health API check" }],
    });
    const validFile = new File([jsonPayload], "cases.json", { type: "application/json" });
    Object.defineProperty(validFile, "text", {
      value: vi.fn().mockResolvedValue(jsonPayload),
    });
    fireEvent.change(fileInput, { target: { files: [validFile] } });

    expect(await screen.findByText("Health API check")).toBeInTheDocument();
    expect(screen.getByText(/Secret Scrubbing \/ Warnings/)).toBeInTheDocument();
    expect(screen.getByText("duplicate")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Commit JSON Import" }));
    await waitFor(() => expect(onImported).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/Imported: 1/)).toBeInTheDocument();
    expect(screen.getByText(/EXA-TC-002/)).toBeInTheDocument();
  });
});
