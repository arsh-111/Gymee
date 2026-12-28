import QRCode from "qrcode";
import { CalendarDays, ChartLine, Dumbbell, House, Wallet } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner } from "@/components/ui/state-view";
import { TabBar } from "@/components/ui/tab-bar";
import { QrFace } from "@/features/attendance/qr-face";
import { WeekCard } from "@/features/attendance/week-card";
import { PaymentsTable } from "@/features/billing/payments-table";
import { NextPaymentCard, PlanCard } from "@/features/billing/plan-card";
import { Figures } from "@/features/dashboard/figures";
import { ExerciseLoop } from "@/features/home-page/exercise-loop";
import { HomePage } from "@/features/home-page/home-page";
import { PhoneScreen } from "@/features/home-page/phone";
import * as sample from "@/features/home-page/sample-member";
import { WorkoutCard } from "@/features/training/workout-card";
import { t } from "@/lib/i18n";

/** The member's bottom menu, drawn without links. */
function Menu({ current }: { current: "home" | "plan" | "fees" }) {
  const items = [
    { href: "home", label: t("shell.home"), icon: House },
    { href: "progress", label: t("shell.progress"), icon: ChartLine },
    { href: "plan", label: t("shell.plan"), icon: CalendarDays },
    { href: "moves", label: t("shell.moves"), icon: Dumbbell },
    { href: "fees", label: t("shell.fees"), icon: Wallet },
  ];
  return (
    <TabBar
      isPreview
      items={items.map((item) => ({ ...item, isCurrent: item.href === current }))}
    />
  );
}

/** The public page. Its phone shows the app's own components with sample figures. Signed-in
 * people go on from "Sign in": the sign-in screen sends each role to its own home. */
export default async function RootPage() {
  // Drawn once when the site is built. The entrance refuses it: it is not a member's code.
  const sampleCode = await QRCode.toDataURL("jymee sample code", { margin: 2, width: 280 });
  const start = (
    <Button variant="primary" fullWidth>
      {t("plan.start")}
    </Button>
  );
  const workout = <WorkoutCard isPreview day={sample.WORKOUT} week={sample.WEEK} action={start} />;
  const week = (
    <WeekCard
      today={sample.TODAY}
      visited={sample.VISITED}
      percent={sample.PRODUCTIVITY_PERCENT}
      figures={sample.VISIT_FIGURES}
    />
  );
  return (
    <HomePage
      hero={
        <PhoneScreen menu={<Menu current="home" />}>
          <Banner tone="ok">{t("checkin.checked_in")}</Banner>
          {week}
          {workout}
        </PhoneScreen>
      }
      workouts={
        <PhoneScreen menu={<Menu current="plan" />}>
          <ExerciseLoop slug="barbell-back-squat" />
          {workout}
        </PhoneScreen>
      }
      checkIn={
        <PhoneScreen menu={<Menu current="home" />}>
          <Banner tone="ok">{t("checkin.checked_in")}</Banner>
          <Card className="stack">
            <h2>{t("qr.title")}</h2>
            <QrFace image={sampleCode} />
          </Card>
          {week}
        </PhoneScreen>
      }
      memberships={
        <PhoneScreen menu={<Menu current="fees" />}>
          <PlanCard facts={sample.PLAN} />
          <NextPaymentCard next={sample.NEXT_PAYMENT}>
            <p className="small">{t("fees.pay_at_desk")}</p>
          </NextPaymentCard>
          <Card>
            <h2>{t("fees.payments")}</h2>
            <PaymentsTable
              payments={sample.PAYMENTS}
              receipt={(payment) => payment.receipt_number}
            />
          </Card>
        </PhoneScreen>
      }
      gymFigures={<Figures data={sample.DAY_AT_THE_GYM} />}
    />
  );
}
