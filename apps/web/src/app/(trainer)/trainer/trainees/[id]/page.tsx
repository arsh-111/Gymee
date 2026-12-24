import { TraineeDetail } from "@/features/trainers/trainee-detail";

export default async function TraineePage({ params }: PageProps<"/trainer/trainees/[id]">) {
  const { id } = await params;
  return <TraineeDetail engagementId={id} />;
}
