import { MembersListScreen } from "@/features/members/members-list-screen";

export default async function MembersPage({ searchParams }: PageProps<"/staff/members">) {
  const { status } = await searchParams;
  return <MembersListScreen initialStatus={typeof status === "string" ? status : ""} />;
}
