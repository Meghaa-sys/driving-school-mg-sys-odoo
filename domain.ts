import {
  instructors,
  cars,
  range,
  durations,
  pupil,
  day,
  time,
  roles,
  type Lesson,
} from "./shared.ts";
const names = [
  pupil,
  "Rahul Iyer",
  "Meera Joshi",
  "Aditya Jain",
  "Sara Khan",
  "Ishaan Das",
  "Nisha Rao",
  "Vivaan Roy",
  "Diya Shah",
  "Aryan Bose",
];
const uid = () => crypto.randomUUID();
export function seed() {
  const lessons: Lesson[] = [];
  for (let d = -2; d < 7; d++)
    for (let i of range(10))
      for (let j of range(5)) {
        if ((i === 6 && d === 0) || ((i + j) % 5 === 4 && i > 0)) continue;
        let start = [420, 540, 645, 840, 990][j] + (i % 3) * 15;
        let name = names[(i + j * 3 + d + 20) % 10];
        if (
          name === pupil &&
          (i >= 8 || d > 1 || (d === 1 && i !== 6) || (d === 0 && i !== 0))
        )
          name = "Guest " + (i + 1);
        let done =
          d < 0 || (d === 0 && start + 60 <= new Date().getHours() * 60);
        lessons.push({
          id: uid(),
          date: day(d),
          start,
          i,
          v: i,
          c: i >= 8 ? 0 : j === 3 && name !== pupil ? 3 : 1,
          name,
          pickup: j % 2 ? "Home" : "School",
          pref: -1,
          verified: done,
          done,
        });
      }
  lessons.push({
    id: uid(),
    date: day(),
    start: 1110,
    i: 0,
    v: 0,
    c: 1,
    name: pupil,
    pickup: "Home",
    pref: -1,
  });
  return {
    lessons,
    blocks: [{ date: day(), kind: "Maintenance", index: 6 }],
    left: 6,
    fees: 2500,
    prices: [3500, 7500, 10500, 700, 450],
    settings: {
      gst: 18,
      open: 6,
      close: 20,
      cancel: 3,
      staff: true,
      parent: false,
    },
    alerts: [] as any[],
    notes: [
      {
        name: pupil,
        text: "Good clutch control. Practise reverse parking.",
        skill: "Parking",
        rating: 3,
        date: day(-3),
        ready: false,
      },
    ],
    leads: names.slice(1).map((name, i): any => ({
      name,
      id: uid(),
      phone: "980000000" + i,
      source: ["Phone", "Walk-in", "WhatsApp"][i % 3],
      stage: i % 6,
      c: 1,
      follow: day(i % 3),
    })),
    payments: [
      { name: pupil, amount: 5000, method: "UPI", date: day(-5), gov: 0 },
    ],
    logs: [] as any[],
    audit: [] as string[],
    quiz: [] as number[],
  };
}
type State = ReturnType<typeof seed>;
export function view(s: State, r: number) {
  const office = r < 2,
    student = r === 3 || r === 4,
    lessons = s.lessons
      .filter(
        (l) =>
          office ||
          (r === 2 && l.i === 0) ||
          (student && l.name === pupil) ||
          r === 5,
      )
      .map((l) => (r === 5 ? { ...l, name: "Reserved", pickup: "" } : l));
  return {
    role: r,
    lessons,
    prices: s.prices,
    gst: office ? s.settings.gst : null,
    settings: r === 0 ? s.settings : { cancel: s.settings.cancel },
    blocks: s.blocks.filter(
      (b) =>
        office ||
        (r === 5 && b.kind === "Maintenance") ||
        (r === 2 && b.index === 0),
    ),
    left: r === 3 ? s.left : null,
    fees: office || r === 3 || (r === 4 && s.settings.parent) ? s.fees : null,
    leads: office ? s.leads : [],
    payments: office ? s.payments : [],
    audit: r === 0 ? s.audit : [],
    quiz: r === 3 ? s.quiz : [],
    alerts: s.alerts.filter((a) => office || a.roles.includes(r)),
    notes: s.notes.filter(
      (n) =>
        office ||
        (student && n.name === pupil) ||
        (r === 2 && lessons.some((l) => l.name === n.name)),
    ),
    logs: s.logs.filter(
      (x) =>
        office ||
        x.role === r ||
        (student && x.name === pupil && x.type === "Licence"),
    ),
  };
}
const fail = (m = "Access denied"): never => {
  throw Error(m);
};
const past = (d: string, t: number) =>
  new Date(d + "T" + time(t)).getTime() < Date.now();
export function find(s: State, b: any, t: number) {
  let { date, c, name, pref = -1, v = -1 } = b,
    end = t + durations[c];
  if (
    !/^\d{4}-\d\d-\d\d$/.test(date) ||
    !Number.isInteger(t) ||
    !durations[c] ||
    past(date, t) ||
    t < s.settings.open * 60 ||
    end > s.settings.close * 60 ||
    (t < 780 && end > 720)
  )
    return;
  const busy = s.lessons.filter(
    (l) => l.date === date && l.start < end && l.start + durations[l.c] > t,
  );
  if (busy.some((l) => l.name === name)) return;
  const free = (k: "i" | "v", idx: number) =>
    !busy.some((l) => l[k] === idx) &&
    !s.blocks.some(
      (x) =>
        x.date === date &&
        x.index === idx &&
        (k === "i" ? x.kind === "Leave" : x.kind === "Maintenance"),
    );
  let pool = range(10).filter((i) => i >= 8 === (c === 0));
  let i = pool.find((i) => (pref === -1 || pref === i) && free("i", i));
  if (b.test) pool.sort((a, b) => count(b) - count(a));
  function count(v: number) {
    return s.lessons.filter((l) => l.name === name && l.done && l.v === v)
      .length;
  }
  let vehicle = pool.find((j) => (v === -1 || v === j) && free("v", j));
  if (i !== undefined && vehicle !== undefined) return { i, v: vehicle };
}
export function change(s: State, r: number, a: any) {
  let { type, id } = a,
    l = s.lessons.find((x) => x.id === id),
    office = r < 2;
  if (!roles[r] || r === 4 || (r === 1 && !s.settings.staff)) fail();
  const alert = (text: string, roles: number[] = []) =>
    s.alerts.unshift({ text, roles });
  if (["Book", "Cancel", "Slots"].includes(type) && (office || r === 3)) {
    if (
      id &&
      (!l ||
        l.done ||
        l.verified ||
        past(l.date, l.start) ||
        (!office && (l.name !== pupil || l.test)))
    )
      fail("Lesson cannot be changed");
    if (l) s.lessons.splice(s.lessons.indexOf(l), 1);
    if (type === "Cancel") {
      if (
        l?.name === pupil &&
        !l.test &&
        new Date(l.date + "T" + time(l.start)).getTime() - Date.now() >=
          s.settings.cancel * 3600000
      )
        s.left++;
      if (!l) fail();
    } else {
      const b = {
        name: office ? String(a.name).trim() : pupil,
        c: office ? a.c : 1,
        pref: a.pref ?? -1,
        v: office ? a.v : -1,
        date: a.date,
        test: office && !!a.test,
        pickup: String(a.pickup || "School"),
      };
      if (!b.name) fail("Enter learner");
      const slots = range(56)
        .map((i) => 360 + i * 15)
        .filter((t) => find(s, b, t));
      if (type === "Slots") {
        const days = range(31)
          .map((j) => day(j, b.date.slice(0, 8) + "01"))
          .filter(
            (date) =>
              date.startsWith(b.date.slice(0, 7)) &&
              range(56).some((j) => find(s, { ...b, date }, 360 + j * 15)),
          );
        return { slots, days };
      }
      const match = find(s, b, a.start);
      if (!match)
        fail(
          "Conflict or unavailable. Try " +
            (slots.slice(0, 4).map(time).join(", ") || "another date"),
        );
      if (l?.name === pupil && !l.test) s.left++;
      if (b.name === pupil && !b.test && --s.left < 0)
        fail("No lessons remaining");
      s.lessons.push({ ...b, ...match, start: a.start, id: uid() });
    }
  } else if (
    ["Maintenance", "Leave"].includes(type) &&
    (office ||
      (r === 2 && type === "Leave") ||
      (r === 5 && type === "Maintenance"))
  ) {
    let index = r === 2 ? 0 : a.index,
      date = a.date,
      k = type === "Leave" ? "i" : "v";
    if (!instructors[index] || date < day()) fail("Invalid resource or date");
    s.blocks.push({ index, date, kind: type });
    for (let x of s.lessons.filter(
      (l) => l.date === date && l[k] === index && !l.done,
    )) {
      if (x.verified || past(date, x.start))
        fail("Active or unclosed lessons require review first");
      const plan = { ...x, v: -1 },
        match = find(
          { ...s, lessons: s.lessons.filter((y) => y !== x) },
          plan,
          x.start,
        );
      if (!match) {
        let options = range(56)
          .map((j) => 360 + j * 15)
          .filter((t) =>
            find({ ...s, lessons: s.lessons.filter((y) => y !== x) }, plan, t),
          );
        fail(
          "No replacement at " +
            time(x.start) +
            ". No changes. Try " +
            (options.slice(0, 4).map(time).join(", ") || "another day"),
        );
      }
      let text =
        instructors[x.i] +
        " → " +
        instructors[match.i] +
        " · " +
        x.name +
        " · " +
        date +
        " " +
        time(x.start) +
        " · " +
        type +
        " · " +
        cars[match.v] +
        " · In-app only";
      alert(text, x.name === pupil ? [3] : []);
      Object.assign(x, match);
    }
  } else if (r === 2 && l && l.i === 0 && ["Scan", "Log"].includes(type)) {
    if (type === "Scan") {
      if (a.code !== "FG:" + l.id || l.date !== day() || l.done || l.verified)
        fail("Invalid QR, wrong day or already scanned");
      l.verified = true;
    } else {
      if (!l.verified || !past(l.date, l.start + durations[l.c]))
        fail("Verify attendance and finish the lesson first");
      s.notes.unshift({
        name: l.name,
        date: day(),
        skill: a.skill,
        rating: a.rating,
        text: a.text,
        ready: !!a.ready,
      });
      l.done = true;
    }
  } else if (type === "Lead" && office) {
    let lead = s.leads.find((x) => x.id === id);
    if (lead) Object.assign(lead, a.data);
    else s.leads.unshift({ ...a.data, id: uid() });
  } else if (
    type === "Payment" &&
    office &&
    a.amount > 0 &&
    a.gov >= 0 &&
    a.gov <= a.amount
  ) {
    if (a.name === pupil) {
      s.fees -= a.amount - a.gov;
      if (s.fees < 0) fail("Amount exceeds balance");
    }
    s.payments.unshift({
      name: a.name,
      amount: a.amount,
      gov: a.gov,
      method: a.method,
      date: day(),
    });
  } else if (type === "Settings" && r === 0) {
    if (a.settings.open >= a.settings.close) fail("Check operating hours");
    s.settings = a.settings;
    s.prices = a.prices;
  } else if (type === "Quiz" && r === 3) s.quiz.unshift(a.score);
  else if (type === "Extra" && r === 3) {
    s.left++;
    s.fees += s.prices[4];
  } else if (
    (r === 2 && ["Availability", "Leave request"].includes(type)) ||
    ((r === 5 || office) && ["Fuel", "Service", "Usage"].includes(type)) ||
    (office && ["Licence", "Approval"].includes(type))
  ) {
    if (type === "Approval" && r !== 0 && a.decision !== "Requested") fail();
    s.logs.unshift({ ...a, role: r, date: day() });
  } else fail();
  s.audit.unshift(
    new Date().toLocaleString() + " · " + roles[r] + " · " + type,
  );
}
