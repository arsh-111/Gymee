import { Suspense } from "react";
import { FakeGoogle } from "@/features/dev/fake-google";

export default function DevGooglePage() {
  return (
    <Suspense>
      <FakeGoogle />
    </Suspense>
  );
}
