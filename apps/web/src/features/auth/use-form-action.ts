"use client";

import { useState } from "react";
import { ApiError } from "@/lib/api";

/** Runs one form submission at a time and keeps its error for the screen. */
export function useFormAction() {
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function run<T>(action: () => Promise<T>): Promise<T | undefined> {
    setIsBusy(true);
    setError(null);
    try {
      return await action();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, "network_error", null));
      return undefined;
    } finally {
      setIsBusy(false);
    }
  }

  return { isBusy, error, setError, run };
}
