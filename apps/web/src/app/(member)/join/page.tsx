import { Suspense } from "react";
import { JoinScreen } from "@/features/joining/join-screen";

/** `/join` and `/join?code=` from the gym's link or poster (USR-3). */
export default function JoinPage() {
  return (
    <Suspense>
      <JoinScreen />
    </Suspense>
  );
}
