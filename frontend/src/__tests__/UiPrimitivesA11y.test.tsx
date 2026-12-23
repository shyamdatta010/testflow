import { fireEvent, render, renderHook, act, screen } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import {
  Button,
  DataTable,
  Modal,
  NotificationProvider,
  ScreenshotPreviewModal,
  useNotification,
  useObjectUrlPreview,
} from "../components/ui";

describe("UI Primitives Accessibility & Blob Cleanup", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("revokes object URLs on replace, close, and unmount", () => {
    const originalDescriptor = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
    const revokeSpy = vi.fn();
    Object.defineProperty(URL, "revokeObjectURL", {
      value: revokeSpy,
      configurable: true,
      writable: true,
    });
    try {
      const { result, unmount } = renderHook(() => useObjectUrlPreview());

      act(() => result.current.showImage("First", "blob:first-url"));
      act(() => result.current.showImage("Second", "blob:second-url"));
      expect(revokeSpy).toHaveBeenCalledWith("blob:first-url");

      act(() => result.current.close());
      expect(revokeSpy).toHaveBeenCalledWith("blob:second-url");

      act(() => result.current.showImage("Third", "blob:third-url"));
      unmount();
      expect(revokeSpy).toHaveBeenCalledWith("blob:third-url");
    } finally {
      if (originalDescriptor) {
        Object.defineProperty(URL, "revokeObjectURL", originalDescriptor);
      } else {
        delete (URL as { revokeObjectURL?: unknown }).revokeObjectURL;
      }
    }
  });

  it("assigns unique ARIA IDs for nested modals and exposes description", () => {
    render(
      <>
        <Modal open onClose={() => undefined} title="Outer Modal" description="Outer desc">
          <p>Outer body</p>
        </Modal>
        <Modal open onClose={() => undefined} title="Inner Modal" description="Inner desc">
          <p>Inner body</p>
        </Modal>
      </>,
    );
    const dialogs = screen.getAllByRole("dialog");
    expect(dialogs).toHaveLength(2);
    expect(dialogs[0].getAttribute("aria-labelledby")).not.toBe(
      dialogs[1].getAttribute("aria-labelledby"),
    );
    expect(dialogs[0].getAttribute("aria-describedby")).toBeTruthy();
  });

  it("sets aria-sort accurately on DataTable sortable headers", () => {
    render(
      <DataTable
        columns={[
          { key: "name", header: "Name", sortable: true, render: (r: { id: string }) => r.id },
          { key: "date", header: "Date", sortable: true, render: (r: { id: string }) => r.id },
        ]}
        rows={[{ id: "row-1" }]}
        rowKey={(r) => r.id}
        sortKey="date"
        sortDirection="desc"
        onSort={() => undefined}
      />,
    );
    const headers = screen.getAllByRole("columnheader");
    expect(headers[0]).toHaveAttribute("aria-sort", "none");
    expect(headers[1]).toHaveAttribute("aria-sort", "descending");
  });

  it("uses assertive role=alert for error toasts and polite role=status for pass toasts", () => {
    function Trigger() {
      const { notify } = useNotification();
      return (
        <>
          <Button onClick={() => notify({ tone: "fail", title: "Failure toast" })}>Fail</Button>
          <Button onClick={() => notify({ tone: "pass", title: "Success toast" })}>Pass</Button>
        </>
      );
    }
    render(
      <NotificationProvider>
        <Trigger />
      </NotificationProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Fail" }));
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Failure toast");
    expect(screen.getByRole("status")).toHaveTextContent("Success toast");
  });

  it("supports zoom in, zoom out, and reset inside ScreenshotPreviewModal", () => {
    render(
      <ScreenshotPreviewModal
        preview={{ kind: "image", title: "Failure Shot", content: "blob:shot-1" }}
        onClose={() => undefined}
      />,
    );
    expect(screen.getByText("100%")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    expect(screen.getByText("125%")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(screen.getByText("100%")).toBeInTheDocument();
  });
});

