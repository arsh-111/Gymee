"use client";

import { useSearchParams } from "next/navigation";
import { Fragment, Suspense, type ReactNode } from "react";

/** Shows what the address asks for, such as `id` in `/staff/members/view?id=...`. Read in the
 * browser, so each page is one plain file that the phone app can carry for every record
 * (docs/decisions/0003). A different value starts the screen afresh. */
export function FromAddress({
  name,
  children,
}: {
  name: string;
  children: (value: string) => ReactNode;
}) {
  return (
    <Suspense>
      <Reader name={name}>{children}</Reader>
    </Suspense>
  );
}

function Reader({ name, children }: { name: string; children: (value: string) => ReactNode }) {
  const value = useSearchParams().get(name) ?? "";
  return <Fragment key={value}>{children(value)}</Fragment>;
}
