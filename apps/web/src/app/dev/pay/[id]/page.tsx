import { FakeCheckout } from "@/features/dev/fake-checkout";

export default async function DevPayPage({ params }: PageProps<"/dev/pay/[id]">) {
  const { id } = await params;
  return <FakeCheckout recordId={id} />;
}
