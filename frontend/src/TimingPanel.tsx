import { sample, simulateTiming } from "./timing";
export function TimingPanel({
  comparison,
  trace,
  time,
  seek,
}: {
  comparison: ReturnType<typeof simulateTiming> | null;
  trace: ReturnType<typeof simulateTiming>;
  time: number;
  seek: (time: number) => void;
}) {
  const { waves } = trace;
  const end = Math.max(trace.end, comparison?.end || 0);
  const other =
    comparison?.waves
      .filter((w) => w.gate.type === "OUTPUT")
      .map((w) => ({
        ...w,
        gate: {
          ...w.gate,
          id: "alt-" + w.gate.id,
          label: "Bù · " + w.gate.label,
        },
      })) || [];
  const x = (t: number) => 110 + (610 * t) / end;
  const outputs = waves.filter((w) => w.gate.type === "OUTPUT");
  const rows = [
    ...outputs,
    ...other,
    ...waves.filter((w) => w.gate.type !== "OUTPUT" && w.events.length > 1),
  ];
  const glitches = outputs.filter((w) => w.hazard);
  return (
    <section className="surface" data-testid="timing">
      <div className="section-head">
        <div>
          <h2>Giản đồ thời gian</h2>
          <p>
            Đổi đầu vào tại t = 1 · Trễ truyền tải theo cấu hình cổng · Đơn vị
            tương đối
          </p>
        </div>
        <button className="secondary" onClick={() => seek(end)}>
          Về cuối
        </button>
      </div>
      <p role="status">
        {glitches.length
          ? glitches.map(({ gate, events, hazard }) => (
              <span key={gate.id} style={{ display: "block", fontWeight: 600 }}>
                {gate.label} · {hazard} · {events.map((e) => e.bit).join(" → ")}{" "}
                · Xung đầu từ {events[1].t} đến {events[2].t} (rộng{" "}
                {+(events[2].t - events[1].t).toFixed(6)})
              </span>
            ))
          : "Không phát hiện hazard đầu ra ở lần chuyển này."}
      </p>
      <label>
        Thời điểm t = {+time.toFixed(6)} / {end}
        <input
          aria-label="Tua thời gian"
          type="range"
          min={0}
          max={end}
          step="any"
          value={time}
          style={{ width: "100%" }}
          onChange={(e) => seek(+e.target.value)}
        />
      </label>
      <div
        className="table-scroll"
        style={{ maxHeight: 390, overflow: "auto" }}
      >
        <svg
          role="img"
          aria-label="Dạng sóng đầu ra và các tín hiệu thay đổi"
          viewBox={`0 0 740 ${rows.length * 44 + 32}`}
          style={{
            width: "100%",
            minWidth: 600,
            display: "block",
            color: "inherit",
            fontSize: 12,
          }}
        >
          {[0, 1, 2, 3, 4].map((i) => (
            <g key={i}>
              <text
                fill="currentColor"
                x={x((end * i) / 4)}
                y={16}
                textAnchor="middle"
              >
                {+((end * i) / 4).toFixed(4)}
              </text>
              <path
                stroke="currentColor"
                opacity=".15"
                d={`M${x((end * i) / 4)} 22v${rows.length * 44}`}
              />
            </g>
          ))}
          {rows.map(({ gate, events, hazard }, i) => {
            const y = (v: number) => 58 + 44 * i - v * 22;
            const label = ["INPUT", "OUTPUT"].includes(gate.type)
              ? gate.label
              : gate.id + " " + gate.type;
            return (
              <g key={gate.id}>
                <title>
                  {label +
                    " · " +
                    events.map((e) => e.t + " → " + e.bit).join(", ")}
                </title>
                <text x={0} y={y(0) - 7} fill="currentColor">
                  {label.slice(0, 10)}
                </text>
                <text x={90} y={y(0) - 7} fill="currentColor">
                  {sample(events, time)}
                </text>
                <path
                  fill="none"
                  stroke={hazard ? "#d97706" : "#059669"}
                  strokeWidth={2.2}
                  d={
                    `M110 ${y(events[0].bit)} ` +
                    events
                      .slice(1)
                      .map((e) => `H${x(e.t)} V${y(e.bit)}`)
                      .join(" ") +
                    " H720"
                  }
                />
              </g>
            );
          })}
          <path
            stroke="currentColor"
            strokeDasharray="4 3"
            d={`M${x(time)} 23v${rows.length * 44}`}
          />
        </svg>
      </div>
      <p className="hint">
        Chỉ hiện đầu ra và các nút đổi mức. Kéo thanh thời gian để xem tín hiệu
        trên sơ đồ. Mỗi lần bật tắt bắt đầu từ trạng thái ổn định.
      </p>
    </section>
  );
}
