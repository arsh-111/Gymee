import { isPhoneApp } from "./phone-app";

/** The folder in the app's own storage for files handed to other apps. */
const SHARED_FOLDER = "shared";

async function toBase64(blob: Blob): Promise<string> {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let text = "";
  for (const byte of bytes) text += String.fromCharCode(byte);
  return btoa(text);
}

/** Another app can open only a file that is on the phone. Returns its address there. */
async function keepOnPhone(blob: Blob, name: string): Promise<string> {
  const { Directory, Filesystem } = await import("@capacitor/filesystem");
  const { uri } = await Filesystem.writeFile({
    path: `${SHARED_FOLDER}/${name}`,
    directory: Directory.Cache,
    data: await toBase64(blob),
    recursive: true,
  });
  return uri;
}

async function share(file: string): Promise<void> {
  const { Share } = await import("@capacitor/share");
  await Share.share({ files: [file] }).catch((error: Error) => {
    // Closing the sheet is a choice, not a failure.
    if (error.message !== "Share canceled") throw error;
  });
}

/** Show a PDF: in a new tab, or from the phone app in the phone's own viewer. */
export async function openPdf(load: () => Promise<Blob>, name: string): Promise<void> {
  if (isPhoneApp) {
    const file = await keepOnPhone(await load(), name);
    const { FileViewer } = await import("@capacitor/file-viewer");
    // A phone with no PDF viewer can still send the file on or keep it.
    await FileViewer.openDocumentFromLocalPath({ path: file }).catch(() => share(file));
    return;
  }
  // Opened before the file is fetched, inside the click, so browsers allow it.
  const tab = window.open("", "_blank");
  try {
    const url = URL.createObjectURL(await load());
    if (tab) tab.location.href = url;
    else window.location.assign(url);
  } catch (error) {
    tab?.close();
    throw error;
  }
}

/** Save a file, such as the payments spreadsheet. The phone app opens the phone's share sheet,
 * to send the file on or keep it. */
export async function saveFile(blob: Blob, name: string): Promise<void> {
  if (isPhoneApp) return share(await keepOnPhone(blob, name));
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

/** Receipts and downloads handed to other apps, and photos taken with the camera, are not the
 * phone's to keep. Each start of the app clears them, and so does signing in or out. */
export async function clearLentFiles(): Promise<void> {
  const { Directory, Filesystem } = await import("@capacitor/filesystem");
  const folders = [
    { path: SHARED_FOLDER, directory: Directory.Cache },
    { path: "Pictures", directory: Directory.External }, // where Capacitor puts a photo taken
  ];
  for (const folder of folders) {
    // Fails only when nothing was put there, so there is no folder.
    await Filesystem.rmdir({ ...folder, recursive: true }).catch(() => undefined);
  }
}
