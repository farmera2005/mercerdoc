import type { ScanStatus } from "../types";

const LABELS: Record<ScanStatus, string> = {
  pending: "Scan pending",
  processing: "Scanning...",
  complete: "Scanned",
  failed: "Scan failed",
};

export function ScanStatusBadge({ status }: { status: ScanStatus }) {
  return <span className={`badge badge-${status}`}>{LABELS[status]}</span>;
}
