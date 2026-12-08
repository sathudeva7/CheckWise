// The eye button shows and hides what was typed, without changing the value.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { PasswordField } from "./PasswordField";

afterEach(cleanup);

function Harness() {
  const [value, setValue] = useState("");
  return (
    <PasswordField
      id="pw"
      label="Password"
      value={value}
      onChange={setValue}
      autoComplete="current-password"
    />
  );
}

describe("PasswordField", () => {
  it("starts hidden", () => {
    render(<Harness />);
    expect(screen.getByLabelText("Password").getAttribute("type")).toBe("password");
    expect(screen.getByRole("button", { name: "Show password" }).getAttribute("aria-pressed")).toBe(
      "false",
    );
  });

  it("shows the typed password, then hides it again, keeping the value", () => {
    render(<Harness />);
    const input = screen.getByLabelText("Password") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "secret123" } });

    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(input.type).toBe("text");
    expect(input.value).toBe("secret123");
    expect(screen.getByRole("button", { name: "Hide password" }).getAttribute("aria-pressed")).toBe(
      "true",
    );

    fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input.type).toBe("password");
    expect(input.value).toBe("secret123");
  });

  it("does not submit the form when the eye is clicked", () => {
    let submitted = false;
    render(
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitted = true;
        }}
      >
        <Harness />
      </form>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(submitted).toBe(false);
  });
});
