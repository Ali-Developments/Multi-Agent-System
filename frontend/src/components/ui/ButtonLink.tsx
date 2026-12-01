import clsx from "clsx";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";

type Variant = "primary" | "secondary" | "quiet";

/** A link that looks like a Button. Use `to` for in-app routes and `href` for anything that leaves the app. */
export function ButtonLink({
  variant = "secondary",
  icon,
  className,
  children,
  ...rest
}: { variant?: Variant; icon?: ReactNode } & (
  | ({ to: LinkProps["to"] } & Omit<LinkProps, "to">)
  | ({ href: string; to?: undefined } & AnchorHTMLAttributes<HTMLAnchorElement>)
)) {
  const classes = clsx("btn", `btn-${variant}`, className);
  if ("to" in rest && rest.to !== undefined) {
    return (
      <Link {...(rest as LinkProps)} className={classes}>
        {icon}
        {children}
      </Link>
    );
  }
  return (
    <a {...(rest as AnchorHTMLAttributes<HTMLAnchorElement>)} className={classes}>
      {icon}
      {children}
    </a>
  );
}
