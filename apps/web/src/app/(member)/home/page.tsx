import { MemberAttendance } from "@/features/attendance/member-attendance";
import { PlanSummary } from "@/features/billing/own-fees";
import { JoinPrompt } from "@/features/joining/own-requests";
import { MemberHomeScreen } from "@/features/member-home/member-home-screen";
import { TrainerRequests } from "@/features/trainers/trainer-requests";
import { TodayWorkout } from "@/features/training/today-workout";
import { TrainingPrompt } from "@/features/training/training-prompt";

export default function MemberHomePage() {
  return (
    <MemberHomeScreen
      prompts={<TrainingPrompt />}
      withoutGym={
        <>
          <TodayWorkout />
          <JoinPrompt />
        </>
      }
    >
      <TrainerRequests />
      <MemberAttendance>
        <TodayWorkout />
        <PlanSummary />
      </MemberAttendance>
    </MemberHomeScreen>
  );
}
