import { FakeCheckout } from "@/features/dev/fake-checkout";

export default async function DevPayPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <FakeCheckout recordId={id} />;
}
