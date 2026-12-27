import { useLayoutEffect, useRef, useState } from "react";
import "./splitter.css";

export function Splitter({ side }: { side: "left" | "right" }) {
  const left = side === "left";
  const key = "logicsynth.panel." + side;
  const min = left ? 198 : 240;
  const initial = left ? 213 : 256;
  const ref = useRef<HTMLDivElement>(null);
  const start = useRef<{ id: number; x: number; width: number } | null>(null);
  const [limit, setLimit] = useState(initial);
  const [width, setWidth] = useState(() => {
    try {
      return Number(localStorage.getItem(key)) || initial;
    } catch {
      return initial;
    }
  });
  const current = Math.round(Math.max(min, Math.min(width, limit)));
  function save(value: number) {
    const clamped = Math.round(Math.max(min, Math.min(value, limit)));
    setWidth(clamped);
    try {
      localStorage.setItem(key, String(clamped));
    } catch {
      /* Session only */
    }
  }
  useLayoutEffect(() => {
    const el = ref.current!;
    const panel = (
      left ? el.previousElementSibling : el.nextElementSibling
    ) as HTMLElement;
    const resize = () => {
      const room = el.parentElement!.clientWidth - 650;
      setLimit(
        Math.max(
          min,
          Math.min(left ? 350 : 420, Math.floor(room * (left ? 0.45 : 0.55))),
        ),
      );
    };
    const observer = new ResizeObserver(resize);
    observer.observe(el.parentElement!);
    resize();
    panel.style.setProperty("--panel-size", current + "px");
    return () => {
      observer.disconnect();
      panel.style.removeProperty("--panel-size");
    };
  }, [current, left, min]);
  return (
    <div
      className="panel-grip"
      ref={ref}
      role="separator"
      tabIndex={0}
      aria-label={left ? "Độ rộng điều hướng" : "Độ rộng cấu hình"}
      aria-orientation="vertical"
      aria-valuenow={current}
      aria-valuemin={min}
      aria-valuemax={limit}
      aria-valuetext={current + " px"}
      title="Kéo hoặc dùng ← → · Shift để chỉnh nhanh · Nhấp đúp để đặt lại"
      onDoubleClick={() => save(initial)}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          save(
            current +
              (e.shiftKey ? 32 : 8) *
                ((e.key === "ArrowRight") === left ? 1 : -1),
          );
        } else if (e.key === "Home") save(min);
        else if (e.key === "End") save(limit);
        else if (e.key === "Enter") save(initial);
        else return;
        e.preventDefault();
      }}
      onPointerDown={(e) => {
        if (e.button !== 0 || !e.isPrimary) return;
        start.current = { id: e.pointerId, x: e.clientX, width: current };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        const a = start.current;
        if (a && a.id === e.pointerId)
          setWidth(
            Math.max(
              min,
              Math.min(limit, a.width + (e.clientX - a.x) * (left ? 1 : -1)),
            ),
          );
      }}
      onLostPointerCapture={() => {
        if (start.current) save(current);
        start.current = null;
      }}
      onPointerCancel={() => {
        if (start.current) setWidth(start.current.width);
        start.current = null;
      }}
    />
  );
}
