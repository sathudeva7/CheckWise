import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DateFilter } from "./DateFilter";

afterEach(cleanup);

describe("DateFilter", () => {
  it("reads 'Any date' while no day is chosen", () => {
    render(<DateFilter id="from" label="From" value="" onChange={() => {}} />);
    expect(screen.getByText("Any date")).toBeTruthy();
  });

  it("shows the chosen day instead of the hint", () => {
    render(<DateFilter id="from" label="From" value="2026-12-08" onChange={() => {}} />);
    expect(screen.queryByText("Any date")).toBeNull();
    expect((screen.getByLabelText("From") as HTMLInputElement).value).toBe("2026-12-08");
  });

  it("passes the picked day on", () => {
    const onChange = vi.fn();
    render(<DateFilter id="to" label="To" value="" onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-12-07" } });
    expect(onChange).toHaveBeenCalledWith("2026-12-07");
  });
});
