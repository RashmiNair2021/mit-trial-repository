import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { EligibilityBadge, EligibilityPanel, FollowUpQuestions, SchemeCard, type Assessment } from "@/components/domain";

const DISCLAIMER = "StartupConnect provides preliminary eligibility guidance. The respective funding authority makes the final eligibility and funding decision.";

const assessment: Assessment = {
  status: "more_info_needed",
  criteria: [
    { rule_key: "a", label: "Applicant is a student", outcome: "met", mandatory: true, kind: "eligibility", evidence: { quote: "Open to students", url: null, page: null } },
    { rule_key: "b", label: "Has DPIIT recognition", outcome: "unknown", mandatory: true, kind: "eligibility", evidence: null },
    { rule_key: "c", label: "Annual revenue below 1 crore", outcome: "not_met", mandatory: false, kind: "eligibility", evidence: null },
  ],
  information_required: [{ fact: "dpiit_recognised", label: "DPIIT recognition", question: "Is your startup recognised by DPIIT?", type: "bool", options: null }],
  missing_documents: [{ code: "budget_estimate", name: "Budget estimate", mandatory: true }],
  notices: [], next_steps: ["Confirm DPIIT status"], conflicts: [], disclaimer: DISCLAIMER,
};

describe("eligibility display", () => {
  it("labels the three indicators in plain language", () => {
    render(<><EligibilityBadge status="potentially_eligible" /><EligibilityBadge status="more_info_needed" /><EligibilityBadge status="not_eligible" /></>);
    expect(screen.getByText("Potentially Eligible")).toBeInTheDocument();
    expect(screen.getByText("More Information Needed")).toBeInTheDocument();
    expect(screen.getByText("Not Eligible")).toBeInTheDocument();
  });
  it("shows met / unknown / not-met criteria, missing documents and the verbatim disclaimer", () => {
    render(<MemoryRouter><EligibilityPanel a={assessment} /></MemoryRouter>);
    expect(screen.getByText(/Applicant is a student/)).toBeInTheDocument();
    expect(screen.getAllByText(/Unknown/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Budget estimate/)).toBeInTheDocument();
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument();
    expect(screen.queryByText(/probability/i)).not.toBeInTheDocument();
  });
  it("submits typed follow-up answers", async () => {
    const onAnswer = vi.fn().mockResolvedValue(undefined);
    render(<FollowUpQuestions questions={assessment.information_required} onAnswer={onAnswer} />);
    fireEvent.change(screen.getByLabelText(/recognised by DPIIT/), { target: { value: "false" } });
    fireEvent.click(screen.getByText(/Save answers/));
    await waitFor(() => expect(onAnswer).toHaveBeenCalledWith({ dpiit_recognised: false }));
  });
});

describe("SchemeCard", () => {
  it("marks synthetic data and does not present the score as a probability", () => {
    render(<MemoryRouter><SchemeCard s={{ id: 1, name: "Demo Grant", summary: "x", organisation: { name: "Demo Org (synthetic)" }, geographic_scope: "national",
      funding_type: "grant", funding_max: 500000, currency: "INR", closes_at: null, opens_at: null, application_status: "rolling", is_demo: true,
      last_verified_at: null, official_url: null, sectors: [], stages: [], eligible_states: [] }} status="potentially_eligible" score={82} reasons={["Matches your sector"]} /></MemoryRouter>);
    expect(screen.getByText("Demo data")).toBeInTheDocument();
    expect(screen.getByText("Up to ₹5 lakh")).toBeInTheDocument();
    expect(screen.getByTitle(/not a probability/)).toBeInTheDocument();
  });
});
