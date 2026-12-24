import { OwnDiet } from "@/features/trainers/diet";
import { TrainerItems } from "@/features/trainers/trainer-items";
import { PlanScreen } from "@/features/training/plan-screen";

/** `/plan` (USR-10, USR-11, APP-5, APP-6, APP-7): a trainer's items first, then the
 * person's diet and their own schedule (Part A "When a trainer is involved"). */
export default function PlanPage() {
  return (
    <PlanScreen
      first={
        <>
          <TrainerItems />
          <OwnDiet />
        </>
      }
    />
  );
}
