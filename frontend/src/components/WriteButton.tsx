import { useQuery } from "@tanstack/react-query";
import type { ComponentProps, ReactNode } from "react";
import { api, getApiKey } from "../lib/api";

type WriteButtonProps = ComponentProps<"button"> & {
  children: ReactNode;
  wrapperClassName?: string;
};

export function WriteButton({
  children,
  disabled = false,
  title,
  className,
  wrapperClassName = "",
  ...buttonProps
}: WriteButtonProps) {
  const auth = useQuery({
    queryKey: ["auth-config"],
    queryFn: api.getAuthConfig,
    staleTime: 5 * 60 * 1000,
  });
  const keyRequired = auth.data?.key_required_for_writes === true;
  const missingKey = keyRequired && !getApiKey();
  const accessUnknown = !auth.isSuccess;
  const tooltip = missingKey
    ? "API key required (Settings)"
    : auth.isError
      ? "Unable to check write access"
      : accessUnknown
        ? "Checking write access"
        : title;
  const button = (
    <button
      {...buttonProps}
      className={className}
      disabled={disabled || missingKey || accessUnknown}
      title={missingKey || auth.isError || accessUnknown ? tooltip : title}
    >
      {children}
    </button>
  );

  if (!missingKey && !auth.isError && !accessUnknown) return button;
  return (
    <span className={`write-action ${wrapperClassName}`.trim()} title={tooltip}>
      {button}
    </span>
  );
}
