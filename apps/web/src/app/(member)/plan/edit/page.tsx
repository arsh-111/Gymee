import { ScheduleEditor } from "@/features/training/schedule-editor";

/** `/plan/edit` (USR-11). `?new=1` starts an empty schedule of the person's own. */
export default async function EditPlanPage({ searchParams }: PageProps<"/plan/edit">) {
  const { new: isNew } = await searchParams;
  return <ScheduleEditor isNew={isNew === "1"} />;
}
