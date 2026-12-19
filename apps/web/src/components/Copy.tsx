import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

export function escapeHtml(s: string): string {
  return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] ?? c);
}

/** HTML for Word/PowerPoint plus plain text (tab-separated for Excel) on the clipboard. */
export async function copyRich(html: string, text: string): Promise<boolean> {
  try {
    if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/html": new Blob([html], { type: "text/html" }),
          "text/plain": new Blob([text], { type: "text/plain" }),
        }),
      ]);
      return true;
    }
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/** A PNG (base64) on the clipboard, ready to paste into Word or PowerPoint. */
export async function copyPng(b64: string): Promise<boolean> {
  try {
    if (typeof ClipboardItem === "undefined" || !navigator.clipboard?.write) return false;
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    await navigator.clipboard.write([
      new ClipboardItem({ "image/png": new Blob([bytes], { type: "image/png" }) }),
    ]);
    return true;
  } catch {
    return false;
  }
}

export function CopyButton({
  onCopy,
  label,
  testId,
}: {
  onCopy: () => Promise<boolean>;
  label: string;
  testId?: string;
}) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");
  return (
    <button
      type="button"
      className="btn !px-2 !py-1 text-xs"
      data-testid={testId}
      onClick={async () => {
        setState((await onCopy()) ? "done" : "failed");
        setTimeout(() => setState("idle"), 1800);
      }}
      title={label}
    >
      {state === "done" ? <Check size={13} aria-hidden /> : <Copy size={13} aria-hidden />}
      <span aria-live="polite">
        {state === "done" ? t("report.copied") : state === "failed" ? t("report.copyFailed") : label}
      </span>
    </button>
  );
}
