export type Gate = {
  id: string;
  type: string;
  label: string;
  inputs: string[];
  delay: number;
  value?: number;
};
type Bits = Record<string, number>;
type Edge = { t: number; bit: number };
export type Wave = { gate: Gate; events: Edge[]; hazard: string };
export function sample(events: Edge[], t: number) {
  let v = events[0].bit;
  for (const e of events) {
    if (e.t > t) break;
    v = e.bit;
  }
  return v;
}
function evaluate(type: string, x: number[]) {
  switch (type) {
    case "OUTPUT":
      return x[0];
    case "NOT":
      return 1 - x[0];
    case "AND":
      return +x.every(Boolean);
    case "OR":
      return +x.some(Boolean);
    case "NAND":
      return +!x.every(Boolean);
    case "NOR":
      return +!x.some(Boolean);
    default:
      throw Error("Cổng chưa hỗ trợ");
  }
}
// Transport model. Use integer ticks so simultaneous arrivals are evaluated once.
// t=0 is a stable pre-state; the input edge is at t=1.
export function simulateTiming(nodes: Gate[], before: Bits, after: Bits) {
  const waves = new Map<string, Wave>();
  let end = 1,
    count = 0;
  for (const g of nodes) {
    const events: Edge[] = [];
    const emit = (t: number, bit: number) => {
      if (!Number.isSafeInteger(Math.round(t * 1e6)))
        throw Error("Độ trễ vượt miền biểu diễn");
      if (events.at(-1)?.bit === bit) return;
      if (++count > 20000) throw Error("Vượt giới hạn 20.000 sự kiện");
      events.push({ t, bit });
      end = Math.max(end, t);
    };
    if (g.type === "INPUT") {
      emit(0, before[g.label] ?? 0);
      emit(1, after[g.label] ?? 0);
    } else if (g.type === "CONST") emit(0, g.value!);
    else {
      const pins = g.inputs.map((id) => waves.get(id)!.events);
      const state = pins.map((pin) => pin[0].bit);
      emit(0, evaluate(g.type, state));
      const changes = pins
        .flatMap((pin, k) => pin.slice(1).map((e) => ({ ...e, k })))
        .sort((a, b) => a.t - b.t);
      for (let i = 0; i < changes.length;) {
        const t = changes[i].t;
        while (i < changes.length && changes[i].t === t) {
          const e = changes[i++];
          state[e.k] = e.bit;
        }
        emit(
          (Math.round(t * 1e6) + Math.round(g.delay * 1e6)) / 1e6,
          evaluate(g.type, state),
        );
      }
    }
    const hazard =
      events.length < 3
        ? ""
        : events[0].bit === events.at(-1)!.bit
          ? "Hazard tĩnh " + events[0].bit
          : "Hazard động";
    waves.set(g.id, { gate: g, events, hazard });
  }
  return { waves: [...waves.values()], end: end + 1 };
}
