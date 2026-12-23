import { api, unwrap } from "@/lib/api";

/** Open a receipt PDF in a new tab. It is fetched through the API client so the active
 * gym is sent with it; the tab is opened first, inside the click, so browsers allow it. */
export async function openReceipt(invoiceId: string): Promise<void> {
  const tab = window.open("", "_blank");
  try {
    const blob = unwrap(
      await api.GET("/api/v1/invoices/{invoice_id}/pdf", {
        params: { path: { invoice_id: invoiceId } },
        parseAs: "blob",
      }),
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
