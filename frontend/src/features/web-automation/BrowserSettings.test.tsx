import { defaultProfiles } from "../../lib/webAutomationApi";
import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { it, expect } from "vitest";
import { BrowserSettings } from "./BrowserSettings";
import { BrowserComparison } from "./BrowserComparison";

function Settings() {
  const [profiles, setProfiles] = useState(defaultProfiles);
  return (
    <BrowserSettings
      profiles={profiles}
      onChange={setProfiles}
      options={[
        { id: "chromium", label: "Chromium", available: true, note: "Installed" },
        { id: "firefox", label: "Firefox", available: true, note: "Installed" },
        {
          id: "webkit",
          label: "WebKit",
          available: false,
          note: "Missing WebKit. Run python -m playwright install webkit.",
        },
      ]}
    />
  );
}

it("keeps independent viewport and mode settings and clearly flags missing installations", () => {
  render(<Settings />);
  expect(screen.getByLabelText("Chromium")).toBeChecked();
  expect(screen.getByLabelText(/WebKit/)).toBeDisabled();
  expect(screen.getByText(/install webkit/)).toBeInTheDocument();
  fireEvent.click(screen.getByLabelText("Firefox"));
  fireEvent.change(screen.getByLabelText("Firefox viewport"), { target: { value: "mobile" } });
  fireEvent.change(screen.getByLabelText("Firefox mode"), { target: { value: "headed" } });
  expect(screen.getByLabelText("Firefox width")).toHaveValue(390);
  expect(screen.getByLabelText("Firefox height")).toHaveValue(844);
  expect(screen.getByLabelText("Chromium width")).toHaveValue(1280);
  expect(screen.getByLabelText("Chromium mode")).toHaveValue("headless");
  fireEvent.change(screen.getByLabelText("Firefox width"), { target: { value: "9999" } });
  expect(screen.getByRole("alert")).toBeInTheDocument();
});

it("pairs durations and compatibility by case without inventing missing results", () => {
  render(
    <BrowserComparison
      results={[
        {
          test_case_id: "1",
          test_case_code: "TC1",
          status: "passed",
          duration_ms: 100,
          actual_output: { browser: "chromium" },
        },
        {
          test_case_id: "1",
          test_case_code: "TC1",
          status: "failed",
          duration_ms: 234,
          actual_output: { browser: "webkit" },
        },
        {
          test_case_id: "2",
          test_case_code: "TC2",
          status: "error",
          duration_ms: 1,
          actual_output: { browser: "webkit" },
        },
      ]}
    />,
  );
  expect(screen.getByText("TC1").closest("tr")).toHaveTextContent(/passed.*100 ms.*failed.*234 ms/);
  expect(screen.getByText("TC2").closest("tr")).toHaveTextContent("No result");
});
