import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import "../i18n";
import i18n from "../i18n";
import type { SavedDebate } from "../api/types";
import { suggestions } from "../lib/mentions";
import fixture from "./__fixtures__/debate.json";
import { RecommendationCard } from "./RecommendationCard";

// a real rules-only debate from the engine ("Is final grade related to study hours?" on students.csv)
const DEBATE = fixture as unknown as SavedDebate;

describe("multi-agent recommendation card", () => {
  it("shows the Advisor-gated method, its checks and the rejected alternative", () => {
    render(<RecommendationCard debate={DEBATE} inReport onReport={() => undefined} />);
    const card = screen.getByTestId("recommendation-card");
    expect(card.dataset.agreement).toBe("consensus");
    expect(card.dataset.method).toBe("spearman");
    expect(screen.getByTestId("recommendation-method").textContent).toContain("Spearman");
    expect(screen.getByText("Pearson correlation")).toBeTruthy();
    expect(screen.getByTestId("debate-stop").dataset.reason).toBe("consensus");
    expect(screen.getByText(/Rules only/)).toBeTruthy();
  });

  it("keeps the full debate collapsed until asked, with evidence and its values", () => {
    render(<RecommendationCard debate={DEBATE} inReport onReport={() => undefined} />);
    const details = screen.getByTestId("debate-transcript") as HTMLDetailsElement;
    expect(details.open).toBe(false);
    fireEvent.click(within(details).getByText(/Show the debate \(5 messages\)/));
    expect(details.open).toBe(true);
    const rows = within(details).getAllByTestId("debate-message");
    expect(rows).toHaveLength(DEBATE.messages.length);
    const ref = within(details).getByText("profile:n_rows");
    expect(ref.getAttribute("title")).toContain("300");
  });

  it("lets the user take the debate out of the report", () => {
    const onReport = vi.fn();
    render(<RecommendationCard debate={DEBATE} inReport onReport={onReport} />);
    fireEvent.click(screen.getByTestId("debate-in-report"));
    expect(onReport).toHaveBeenCalledWith(false);
  });

  it("is translated and offers /debate in the command list", async () => {
    await i18n.changeLanguage("fr");
    render(<RecommendationCard debate={DEBATE} inReport onReport={() => undefined} />);
    expect(screen.getByText("Recommandation (multi-agents)")).toBeTruthy();
    await i18n.changeLanguage("en");
    const items = suggestions(
      "/",
      "deb",
      [],
      [],
      (c) => c,
      (x) => x,
    );
    expect(items.map((x) => x.label)).toContain("/debate");
  });
});
