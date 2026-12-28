"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import { t } from "@/lib/i18n";
import styles from "./ui.module.css";

/** A modal built on the native <dialog>, so focus and Escape work by keyboard. On phones
 * it is a bottom sheet. A tap outside does not close it: that would lose a half-filled form. */
export function Dialog({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}) {
  const titleId = useId();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} className={styles.dialog} onClose={onClose} aria-labelledby={titleId}>
      <h2 id={titleId}>{title}</h2>
      {children}
      {/* Last, so opening the dialog puts the focus on its first field. */}
      <button
        type="button"
        className={styles.dialogClose}
        aria-label={t("common.close")}
        onClick={onClose}
      >
        <X size={20} aria-hidden="true" />
      </button>
    </dialog>
  );
}
