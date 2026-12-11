import { beforeEach, describe, expect, it } from "vitest";
import { deadlineText, money, titleCase } from "@/lib/format";
import { clearCompare, getCompare, MAX_COMPARE, toggleCompare } from "@/lib/compare";

describe("money", () => {
  it("formats INR in lakh and crore", () => {
    expect(money(500000)).toBe("₹5 lakh");
    expect(money(25000000)).toBe("₹2.5 crore");
    expect(money(9000)).toBe("₹9,000");
  });
  it("never invents an amount", () => {
    expect(money(null)).toBe("Not stated");
    expect(money(undefined)).toBe("Not stated");
  });
  it("keeps foreign currencies", () => { expect(money(50000, "USD")).toBe("USD 50,000"); });
});

describe("deadlineText", () => {
  it("handles statuses without dates", () => {
    expect(deadlineText({ application_status: "rolling", closes_at: null })).toBe("Rolling applications");
    expect(deadlineText({ application_status: "closed", closes_at: "2020-01-01" })).toBe("Closed");
    expect(deadlineText({ application_status: "unknown", closes_at: null })).toBe("Deadline not confirmed");
  });
  it("shows days left for open schemes", () => {
    const d = new Date(); d.setDate(d.getDate() + 10);
    const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    expect(deadlineText({ application_status: "open", closes_at: iso })).toContain("10 days left");
  });
});

describe("titleCase", () => { it("works", () => expect(titleCase("under_review")).toBe("Under Review")); });

describe("compare tray", () => {
  beforeEach(() => clearCompare());
  it("caps at four", () => {
    for (let i = 1; i <= MAX_COMPARE; i++) expect(toggleCompare(i).error).toBeUndefined();
    const r = toggleCompare(99);
    expect(r.error).toMatch(/up to 4/);
    expect(getCompare()).toEqual([1, 2, 3, 4]);
  });
  it("toggles off", () => { toggleCompare(7); toggleCompare(7); expect(getCompare()).toEqual([]); });
});
