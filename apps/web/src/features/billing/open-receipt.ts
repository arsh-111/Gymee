import { api, unwrap } from "@/lib/api";

/** Open a receipt PDF in a new tab. It is fetched through the API client so the active
 * gym is sent with it; the tab is opened first, inside the click, so browsers allow it. */
export async function openReceipt(invoiceId: string, { isOwn = false } = {}): Promise<void> {
  const tab = window.open("", "_blank");
  try {
    // A member may open only their own receipts, through the /me route.
    const path = isOwn
      ? "/api/v1/me/invoices/{invoice_id}/pdf"
      : "/api/v1/invoices/{invoice_id}/pdf";
    const blob = unwrap(
      await api.GET(path, { params: { path: { invoice_id: invoiceId } }, parseAs: "blob" }),
    ) as unknown as Blob;
    const url = URL.createObjectURL(blob);
    if (tab) tab.location.href = url;
    else window.location.assign(url);
  } catch (error) {
    tab?.close();
    throw error;
  }
}

/** Save a file the API returns, such as the payments spreadsheet. */
export function saveFile(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
