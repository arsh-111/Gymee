"use client";

import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, fileBody, unwrap } from "@/lib/api";
import { saveFile } from "@/lib/files";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

type ImportCheck = components["schemas"]["ImportCheck"];

const SAMPLE =
  "name,mobile,plan_months,starts_on,ends_on,balance_rupees\nRahul Patil,9876543210,3,01/10/2026,,500\n";

/** MEM-2: check the ledger file, show every row with an error, then import in one go. */
export function ImportScreen() {
  const [file, setFile] = useState<File | null>(null);
  const [check, setCheck] = useState<ImportCheck | null>(null);
  const [result, setResult] = useState<{ added: number; skipped: number } | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function runCheck(event: React.FormEvent) {
    event.preventDefault();
    if (!file) return;
    setResult(null);
    const checked = await run(async () =>
      unwrap(await api.POST("/api/v1/members/import/check", fileBody("file", file))),
    );
    if (checked) setCheck(checked);
  }

  async function runImport() {
    if (!file) return;
    const saved = await run(async () =>
      unwrap(await api.POST("/api/v1/members/import", fileBody("file", file))),
    );
    if (saved) {
      setResult(saved);
      setCheck(null);
    }
  }

  async function saveSample() {
    await run(() => saveFile(new Blob([SAMPLE], { type: "text/csv" }), "ledger-sample.csv"));
  }

  return (
    <>
      <PageHeader title={t("import.title")} subtitle={t("import.subtitle")} />
      <div className="stack">
        {result && (
          <Banner tone="ok">
            {t("import.done", { added: result.added, skipped: result.skipped })}{" "}
            <Link href="/staff/members">{t("import.see_members")}</Link>
          </Banner>
        )}
        <Card>
          <p>{t("import.columns")}</p>
          <button type="button" className="link-button" onClick={() => void saveSample()}>
            {t("import.sample")}
          </button>
          <form onSubmit={runCheck} className="stack" noValidate>
            <TextField
              label={t("import.file")}
              type="file"
              accept=".csv,.xlsx"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setCheck(null);
              }}
            />
            <FormError error={error} />
            <div>
              <Button type="submit" variant="primary" disabled={!file || isBusy}>
                {t("import.check")}
              </Button>
            </div>
          </form>
        </Card>
        {check && (
          <Card aria-labelledby="check-title">
            <h2 id="check-title">{t("import.result_title")}</h2>
            <p>
              {t("import.summary", {
                total: check.total,
                ready: check.ready,
                existing: check.existing,
              })}
            </p>
            {check.errors.length > 0 ? (
              <>
                <Banner tone="bad">{t("import.fix_rows", { count: check.errors.length })}</Banner>
                <div
                  className="table-wrap"
                  role="region"
                  aria-label={t("import.problems")}
                  tabIndex={0}
                >
                  <table className="table">
                    <thead>
                      <tr>
                        <th>{t("import.row")}</th>
                        <th>{t("import.name")}</th>
                        <th>{t("import.problems")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {check.errors.map((row) => (
                        <tr key={row.line}>
                          <td>{row.line}</td>
                          <td>{row.name || "—"}</td>
                          <td>{row.messages.join(" ")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <Button
                variant="primary"
                onClick={() => void runImport()}
                disabled={isBusy || check.ready === 0}
              >
                {t("import.save", { count: check.ready })}
              </Button>
            )}
          </Card>
        )}
      </div>
    </>
  );
}
