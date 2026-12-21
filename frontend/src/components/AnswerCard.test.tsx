import { render, screen } from "@testing-library/react";
import { AnswerCard } from "./AnswerCard";
import type { AgentResponse } from "../api/types";

const base: AgentResponse = {
  intent: "rank", answer: "Miami is highest.", confidence: "high",
  ranking: [{ hub: "Miami", hazard: "hurricane", score: 81.234, band: "high" }],
  evidence: [], assumptions: ["10-year baseline"], limitations: ["Point location"], follow_ups: [],
};

describe("AnswerCard", () => {
  it("renders answer, ranking, confidence, assumptions and limitations", () => {
    render(<AnswerCard response={base} />);
    expect(screen.getByText("Miami is highest.")).toBeInTheDocument();
    expect(screen.getByText("Confidence: high")).toBeInTheDocument();
    expect(screen.getByText("81.2")).toBeInTheDocument();
    expect(screen.getByText("10-year baseline")).toBeInTheDocument();
    expect(screen.getByText("Point location")).toBeInTheDocument();
  });
  it("omits the table when there is no ranking but keeps the limitations section", () => {
    render(<AnswerCard response={{ ...base, ranking: [] }} />);
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByText(/Assumptions & limitations/)).toBeInTheDocument();
  });
});
