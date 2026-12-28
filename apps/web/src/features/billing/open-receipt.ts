import { api, unwrap } from "@/lib/api";
import { openPdf } from "@/lib/files";

/** Open the PDF receipt of a payment that has one. It is fetched through the API client so the
 * active gym is sent with it. */
export function openReceipt(
  payment: { invoice_id: string | null; receipt_number: string | null },
  { isOwn = false } = {},
): Promise<void> {
  // A member may open only their own receipts, through the /me route.
  const path = isOwn ? "/api/v1/me/invoices/{invoice_id}/pdf" : "/api/v1/invoices/{invoice_id}/pdf";
  return openPdf(
    async () =>
      unwrap(
        await api.GET(path, {
          params: { path: { invoice_id: payment.invoice_id as string } },
          parseAs: "blob",
        }),
      ) as unknown as Blob,
    `receipt-${payment.receipt_number}.pdf`,
  );
}
