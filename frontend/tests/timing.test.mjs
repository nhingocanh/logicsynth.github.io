import test from "node:test";
import assert from "node:assert/strict";
import { simulateTiming, sample } from "../.timing/timing.js";
const gate = (id, type, inputs = [], delay = 1) => ({
  id,
  type,
  label: id,
  inputs,
  delay,
});
const demo = (d = 1) => [
  gate("A", "INPUT"),
  gate("B", "INPUT"),
  gate("C", "INPUT"),
  gate("N", "NOT", ["A"], d),
  gate("P", "AND", ["A", "B"]),
  gate("Q", "AND", ["N", "C"]),
  gate("S", "OR", ["P", "Q"]),
  gate("F", "OUTPUT", ["S"], 0),
];
function run(nodes) {
  return simulateTiming(
    nodes,
    { A: 1, B: 1, C: 1 },
    { A: 0, B: 1, C: 1 },
  ).waves.at(-1);
}
test("static 1 hazard", () => {
  const wave = run(demo());
  assert.equal(wave.hazard, "Hazard tĩnh 1");
  assert.deepEqual(wave.events, [
    { t: 0, bit: 1 },
    { t: 3, bit: 0 },
    { t: 4, bit: 1 },
  ]);
  assert.equal(sample(wave.events, 3.5), 0);
});
test("simultaneous transitions are atomic", () =>
  assert.equal(run(demo(0)).events.length, 1));
test("fractional delay", () => assert.equal(run(demo(0.25)).events[2].t, 3.25));
test("dual hazard", () => {
  const ns = demo().map((g) => ({
    ...g,
    type: { AND: "OR", OR: "AND" }[g.type] ?? g.type,
  }));
  const w = simulateTiming(
    ns,
    { A: 0, B: 0, C: 0 },
    { A: 1, B: 0, C: 0 },
  ).waves.at(-1);
  assert.equal(w.hazard, "Hazard tĩnh 0");
});
test("tied universal gates", () => {
  for (const type of ["NAND", "NOR"])
    assert.equal(
      run([gate("A", "INPUT"), gate("G", type, ["A", "A"])]).events[1].bit,
      1,
    );
});
