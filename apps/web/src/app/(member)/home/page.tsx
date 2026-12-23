import { MemberAttendance } from "@/features/attendance/member-attendance";
import { PlanSummary } from "@/features/billing/own-fees";
import { JoinPrompt } from "@/features/joining/own-requests";
import { MemberHomeScreen } from "@/features/member-home/member-home-screen";
import { TodayWorkout } from "@/features/training/today-workout";
import { TrainingPrompt } from "@/features/training/training-prompt";

export default function MemberHomePage() {
  return (
    <MemberHomeScreen
      prompts={
        <>
          <TrainingPrompt />
          <TodayWorkout />
        </>
      }
      withoutGym={<JoinPrompt />}
    >
      <PlanSummary />
      <MemberAttendance />
    </MemberHomeScreen>
  );
}
