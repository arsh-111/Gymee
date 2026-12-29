"use client";

import { MembersListScreen } from "@/features/members/members-list-screen";
import { FromAddress } from "@/lib/from-address";

export default function MembersPage() {
  return (
    <FromAddress name="status">
      {(status) => <MembersListScreen initialStatus={status} />}
    </FromAddress>
  );
}
