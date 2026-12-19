import test from "node:test";
import assert from "node:assert/strict";
import { seed, view, change } from "./domain.ts";
import { day, pupil } from "./shared.ts";
const booking = {
  type: "Book",
  date: day(15),
  name: "Example",
  c: 1,
  pref: 0,
  v: 0,
  start: 540,
};
test("concurrent resources and conflict checks", () => {
  let s = seed();
  change(s, 0, booking);
  for (let update of [
    { v: 1, name: "Other" },
    { pref: 1, name: "Other" },
    { pref: 1, v: 1 },
  ])
    assert.throws(
      () => change(s, 0, { ...booking, ...update, start: 555 }),
      /Conflict/,
    );
  change(s, 0, { ...booking, pref: 1, v: 1, name: "Other" });
  change(s, 0, { ...booking, start: 585 });
});
test("role isolation and read only parent", () => {
  let s = seed();
  assert(view(s, 2).lessons.every((l) => l.i === 0));
  assert(view(s, 4).lessons.every((l) => l.name === pupil));
  assert.equal(view(s, 4).fees, null);
  assert.equal(view(s, 3).payments.length, 0);
  assert.throws(() => change(s, 4, booking));
  assert.throws(() => change(s, 2, { type: "Settings" }));
});
test("booking, slots, reschedule and cancellation", () => {
  let s = seed(),
    left = s.left;
  assert(change(s, 3, { ...booking, type: "Slots" }).slots.includes(540));
  change(s, 3, booking);
  let id = s.lessons.at(-1).id;
  assert.equal(s.left, left - 1);
  change(s, 3, { ...booking, id, start: 600 });
  assert.equal(s.left, left - 1);
  change(s, 3, { type: "Cancel", id: s.lessons.at(-1).id });
  assert.equal(s.left, left);
});
test("maintenance and instructor replacement", () => {
  let s = seed();
  change(s, 0, { ...booking, pref: -1 });
  change(s, 5, { type: "Maintenance", date: booking.date, index: 0 });
  assert.notEqual(s.lessons.at(-1).v, 0);
  change(s, 2, { type: "Leave", date: booking.date });
  assert.notEqual(s.lessons.at(-1).i, 0);
  assert.equal(s.alerts.length, 2);
});
test("strict preference aborts snapshot", () => {
  let s = seed();
  change(s, 0, booking);
  let draft = structuredClone(s);
  assert.throws(
    () => change(draft, 0, { type: "Leave", date: booking.date, index: 0 }),
    /No replacement/,
  );
  assert.equal(s.blocks.length, 1);
});
test("QR validation and duplicate protection", () => {
  let s = seed(),
    l = s.lessons.find((l) => l.date === day() && l.i === 0 && !l.done);
  assert.throws(() =>
    change(s, 2, { type: "Scan", id: l.id, code: "invalid" }),
  );
  let a = { type: "Scan", id: l.id, code: "FG:" + l.id };
  change(s, 2, a);
  assert(l.verified);
  assert.throws(() => change(s, 2, a));
});
test("CRM, payments and approvals", () => {
  let s = seed();
  change(s, 1, { type: "Lead", id: s.leads[0].id, data: { stage: 4 } });
  assert.equal(s.leads[0].stage, 4);
  change(s, 1, {
    type: "Payment",
    name: pupil,
    amount: 500,
    gov: 100,
    method: "Cash",
  });
  assert.equal(s.fees, 2100);
});
