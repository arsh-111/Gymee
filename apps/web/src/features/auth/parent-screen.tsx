"use client";

import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { useKeptState } from "@/lib/use-kept-state";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";
import { useFormAction } from "./use-form-action";
import styles from "./auth.module.css";

const POINTS = ["account", "gym", "training", "health", "never"];

type Answer = "agreed" | "refused" | "withdrawn";

function subscribeToHash(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** Part A "Privacy": a parent agrees for a child under 18, on their own phone. The part of the
 * address after the # says which child; the browser sends it to no one but our API. The same
 * link later takes the consent back. */
export function ParentScreen() {
  const token = useSyncExternalStore(
    subscribeToHash,
    () => window.location.hash.slice(1),
    () => null,
  );
  // Another child's link can open in the same tab, and must not show the answer given for this one.
  return <ParentLink key={token} token={token} />;
}

function ParentLink({ token }: { token: string | null }) {
  const link = useApi(
    // An address without its last part is no link: the API answers as for an expired one.
    async () =>
      unwrap(
        await api.POST("/api/v1/parent-consent/open", { body: { token: token || "missing" } }),
      ),
    [token],
    { enabled: token !== null },
  );
  const [answer, setAnswer] = useState<Answer | null>(null);
  return (
    <AuthFrame title={t("parent.title")}>
      <StateView loadable={link}>
        {({ child_name: name, has_agreed }) => {
          if (answer)
            return (
              <Banner tone={answer === "agreed" ? "ok" : "warn"}>
                {t(`parent.${answer}`, { name })}
              </Banner>
            );
          const props = { token: token ?? "", name, onAnswer: setAnswer };
          return has_agreed ? <TakeBack {...props} /> : <Ask {...props} />;
        }}
      </StateView>
    </AuthFrame>
  );
}

type AskProps = { token: string; name: string; onAnswer: (answer: Answer) => void };

/** What the parent agrees to, and two answers of the same weight. */
function Ask({ token, name, onAnswer }: AskProps) {
  const [parentName, setParentName] = useKeptState("parent.name", "");
  const [birthDate, setBirthDate] = useKeptState("parent.birth", "");
  const { isBusy, error, run } = useFormAction();

  async function agree(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () => {
      unwrap(
        await api.POST("/api/v1/parent-consent/agree", {
          body: { token, name: parentName, date_of_birth: birthDate },
        }),
      );
      return true;
    });
    if (done) onAnswer("agreed");
  }

  return (
    <form className="stack" onSubmit={agree} noValidate>
      <p>{t("parent.intro", { name })}</p>
      <h2>{t("parent.keeps_title")}</h2>
      <ul className={styles.points}>
        {POINTS.map((point) => (
          <li key={point}>{t(`parent.keeps_${point}`, { name })}</li>
        ))}
      </ul>
      <p>
        <Link href="/privacy">{t("signup.read_notice")}</Link>
      </p>
      <FormError error={error} />
      <TextField
        label={t("parent.name")}
        autoComplete="name"
        value={parentName}
        onChange={(e) => setParentName(e.target.value)}
        required
      />
      <TextField
        label={t("parent.birth_date")}
        hint={t("parent.birth_hint")}
        type="date"
        autoComplete="bday"
        value={birthDate}
        onChange={(e) => setBirthDate(e.target.value)}
        required
      />
      <p className="small">{t("parent.statement", { name })}</p>
      <div className="grid-tight">
        <Button type="submit" disabled={isBusy || !parentName.trim() || !birthDate}>
          {t("parent.agree")}
        </Button>
        <Button onClick={() => onAnswer("refused")} disabled={isBusy}>
          {t("parent.refuse")}
        </Button>
      </div>
    </form>
  );
}

function TakeBack({ token, name, onAnswer }: AskProps) {
  const { isBusy, error, run } = useFormAction();

  async function takeBack() {
    if (!window.confirm(t("parent.confirm_take_back", { name }))) return;
    const done = await run(async () => {
      unwrap(await api.POST("/api/v1/parent-consent/withdraw", { body: { token } }));
      return true;
    });
    if (done) onAnswer("withdrawn");
  }

  return (
    <div className="stack">
      <p>{t("parent.has_agreed", { name })}</p>
      <p>{t("parent.take_back_means", { name })}</p>
      <FormError error={error} />
      <Button variant="danger" onClick={() => void takeBack()} disabled={isBusy}>
        {t("parent.take_back")}
      </Button>
    </div>
  );
}
