import clsx from "clsx";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Primary is cobalt: use it for the single main action in a view. */
  variant?: "primary" | "secondary" | "quiet";
  icon?: ReactNode;
}

export function Button({ variant = "secondary", icon, className, children, type = "button", ...rest }: ButtonProps) {
  return (
    <button type={type} className={clsx("btn", `btn-${variant}`, className)} {...rest}>
      {icon}
      {children}
    </button>
  );
}
