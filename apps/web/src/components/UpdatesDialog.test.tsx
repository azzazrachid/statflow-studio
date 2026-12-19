import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import "../i18n";
import { AUTO_CHECK_KEY, checkForUpdate } from "../lib/updates";
import { UpdatesDialog } from "./UpdatesDialog";

describe("updates", () => {
  beforeEach(() => localStorage.clear());

  it("never checks in the browser and points to the download page", async () => {
    expect(await checkForUpdate()).toEqual({ kind: "unsupported" });
    render(<UpdatesDialog onClose={() => {}} />);
    expect(await screen.findByRole("link", { name: "download page" })).toBeTruthy();
  });

  it("checking at start is off until the person turns it on", () => {
    render(<UpdatesDialog onClose={() => {}} initial={{ kind: "unsupported" }} />);
    const box = screen.getByTestId("updates-auto") as HTMLInputElement;
    expect(box.checked).toBe(false);
    fireEvent.click(box);
    expect(localStorage.getItem(AUTO_CHECK_KEY)).toBe("1");
  });

  it("asks before installing an available update", () => {
    render(
      <UpdatesDialog
        onClose={() => {}}
        initial={{ kind: "available", current: "0.3.0", version: "0.4.0", notes: "Classic menus" }}
      />,
    );
    expect(screen.getByText("StatFlow Studio 0.4.0 is available (you have 0.3.0).")).toBeTruthy();
    expect(screen.getByText("Classic menus")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Install and restart/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Not now" })).toBeTruthy();
  });
});
