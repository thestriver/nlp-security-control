import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CommandInput } from "./CommandInput";

describe("CommandInput", () => {
  it("calls onSubmit with trimmed text when form is submitted", async () => {
    const onSubmit = vi.fn();
    render(<CommandInput onSubmit={onSubmit} loading={false} />);

    await userEvent.type(
      screen.getByPlaceholderText(/security command/i),
      "arm the system"
    );
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(onSubmit).toHaveBeenCalledOnce();
    expect(onSubmit).toHaveBeenCalledWith("arm the system");
  });

  it("disables input and submit button while loading", () => {
    render(<CommandInput onSubmit={vi.fn()} loading={true} />);
    expect(screen.getByPlaceholderText(/security command/i)).toBeDisabled();
    expect(screen.getByRole("button", { name: /sending/i })).toBeDisabled();
  });

  it("does not submit when input is empty", async () => {
    const onSubmit = vi.fn();
    render(<CommandInput onSubmit={onSubmit} loading={false} />);

    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("fills input when an example command is clicked", async () => {
    render(<CommandInput onSubmit={vi.fn()} loading={false} />);

    await userEvent.click(screen.getByTitle("arm the system"));

    expect(screen.getByPlaceholderText(/security command/i)).toHaveValue(
      "arm the system"
    );
  });
});
