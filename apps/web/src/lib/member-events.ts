"use client";

import { useEffect, useEffectEvent } from "react";

const EVENT = "gymee:member-changed";

/** Tell every open part of a member's page that the member changed (a payment, a freeze),
 * so features that do not import each other still show the same facts. */
export function notifyMemberChanged(memberId: string): void {
  window.dispatchEvent(new CustomEvent(EVENT, { detail: memberId }));
}

export function useMemberChanged(memberId: string, onChange: () => void): void {
  const handle = useEffectEvent((event: Event) => {
    if ((event as CustomEvent<string>).detail === memberId) onChange();
  });
  useEffect(() => {
    const listener = (event: Event) => handle(event);
    window.addEventListener(EVENT, listener);
    return () => window.removeEventListener(EVENT, listener);
  }, []);
}
