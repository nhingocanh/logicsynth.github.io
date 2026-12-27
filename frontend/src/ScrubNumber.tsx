import { useRef } from "react";

// Keep native keyboard editing. Start scrubbing only after a deliberate movement.
export function ScrubNumber({
  label,
  value,
  change,
}: {
  label: string;
  value: number;
  change: (next: number) => void;
}) {
  const origin = useRef<{ x: number; value: number; id: number } | null>(null);
  return (
    <input
      aria-label={label}
      type="number"
      min="0"
      step=".1"
      value={value}
      title="Nhập số hoặc kéo ngang · Shift để chỉnh từng đơn vị · Esc để hủy"
      style={{ touchAction: "pan-y", cursor: "ew-resize" }}
      onChange={(e) => change(Math.max(0, Number(e.target.value)))}
      onPointerDown={(e) => {
        if (
          !e.isPrimary ||
          e.button !== 0 ||
          e.clientX > e.currentTarget.getBoundingClientRect().right - 18
        )
          return;
        origin.current = { x: e.clientX, value, id: e.pointerId };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        const a = origin.current;
        if (!a || a.id !== e.pointerId) return;
        const step = Math.trunc((e.clientX - a.x) / 6);
        const next = Math.max(
          0,
          Math.round(a.value * 10 + step * (e.shiftKey ? 10 : 1)) / 10,
        );
        if (next !== value) change(next);
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape" && origin.current) {
          change(origin.current.value);
          origin.current = null;
        }
      }}
      onPointerCancel={() => {
        if (origin.current) change(origin.current.value);
        origin.current = null;
      }}
      onLostPointerCapture={() => {
        origin.current = null;
      }}
    />
  );
}

export function ZoomControl({
  zoom,
  change,
  fit,
}: {
  zoom: number;
  change: (n: number) => void;
  fit: () => void;
}) {
  const start = useRef<{ id: number; x: number; zoom: number } | null>(null);
  function update(n: number) {
    change(Math.min(3, Math.max(0.05, Math.round(n * 100) / 100)));
  }
  return (
    <span
      role="slider"
      tabIndex={0}
      aria-label="Thu phóng sơ đồ"
      aria-valuemin={5}
      aria-valuemax={300}
      aria-valuenow={Math.round(zoom * 100)}
      aria-valuetext={Math.round(zoom * 100) + "%"}
      title="Kéo để thu phóng · Nhấp đúp để vừa khung"
      style={{ touchAction: "none", userSelect: "none", cursor: "ew-resize" }}
      onDoubleClick={fit}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight" || e.key === "ArrowUp") update(zoom + 0.05);
        else if (e.key === "ArrowLeft" || e.key === "ArrowDown")
          update(zoom - 0.05);
        else if (e.key === "Home") update(0.05);
        else if (e.key === "End") update(3);
        else if (e.key === "Enter") fit();
        else return;
        e.preventDefault();
      }}
      onPointerDown={(e) => {
        if (e.button !== 0 || !e.isPrimary) return;
        start.current = { id: e.pointerId, x: e.clientX, zoom };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        const a = start.current;
        if (a && a.id === e.pointerId)
          update(a.zoom + (e.clientX - a.x) * 0.005);
      }}
      onPointerCancel={() => {
        if (start.current) change(start.current.zoom);
        start.current = null;
      }}
      onLostPointerCapture={() => {
        start.current = null;
      }}
    >
      {Math.round(zoom * 100)}%
    </span>
  );
}
