import { useEffect, useState } from "react";
import {
  CalendarPlus,
  ChevronLeft,
  ChevronRight,
  Clock,
  MapPin,
} from "lucide-react";
import {
  instructors,
  cars,
  courses,
  range,
  day,
  time,
  durations,
  pupil,
} from "./shared";
import { Month, Panel, Select, fmt } from "./ui";
import { api } from "./client";
export const end = (l) => l.start + durations[l.c];
export function LessonCard({ l, open }: any) {
  return (
    <button className={"lesson c" + l.c} onClick={() => open("Lesson", l)}>
      <strong>
        {time(l.start)} – {time(end(l))} · {l.name}
      </strong>
      <span>
        {l.test ? "RTO test" : courses[l.c]} · {cars[l.v]}
      </span>
      <span>
        <MapPin size={13} /> {l.pickup} · {instructors[l.i]}
      </span>
      <b>{l.done ? "Completed" : l.verified ? "Checked in" : "Scheduled"}</b>
    </button>
  );
}
export function Booking({ s, l = {}, send }: any) {
  let learner = s.role === 3;
  const [date, set] = useState(l.date || day()),
    [pref, P] = useState(l.pref ?? -1),
    [v, V] = useState(l.v ?? -1),
    [c, C] = useState(l.c ?? 1),
    [name, N] = useState(l.name || pupil),
    [pick, H] = useState(l.pickup === "Home" ? 1 : 0),
    [start, T] = useState(l.start ?? -1),
    [slots, S] = useState<number[]>([]),
    [days, D] = useState([]),
    [loading, L] = useState(true);
  let body = {
    date,
    pref,
    v,
    c,
    name: name.trim(),
    pickup: pick ? "Home" : "School",
    id: l.id,
    start,
    test: l.test,
  };
  useEffect(() => {
    let active = true;
    L(true);
    api({ ...body, type: "Slots" })
      .then((x) => {
        if (active) {
          S(x.slots);
          D(x.days);
          L(false);
        }
      })
      .catch(() => {
        if (active) {
          L(false);
          S([]);
        }
      });
    return () => {
      active = false;
    };
  }, [date, pref, v, c, name]);
  if (learner && !l.id && !s.left)
    return (
      <button className="primary" onClick={() => send({ type: "Extra" })}>
        Add an extra lesson · ₹{s.prices[4]} to balance
      </button>
    );
  return (
    <div className="stack">
      {!learner && (
        <>
          <label>
            Learner
            <input required value={name} onChange={(e) => N(e.target.value)} />
          </label>
          <Select label="Course" list={courses} value={c} set={C} />
        </>
      )}
      <div className="pair">
        <Select
          label="Instructor"
          any="Any eligible"
          list={instructors}
          value={pref}
          set={P}
        />
        <Select label="Pickup" list={["School", "Home"]} value={pick} set={H} />
      </div>
      {!learner && (
        <>
          <label className="inline">
            <input
              type="checkbox"
              checked={pref === -1 && v === -1}
              onChange={(e) => {
                P(e.target.checked ? -1 : c === 0 ? 8 : 0);
                V(e.target.checked ? -1 : c === 0 ? 8 : 0);
              }}
            />
            Auto-allocate both resources
          </label>
          <Select
            label="Vehicle"
            any={l.test ? "Most used available" : "Any available"}
            list={cars}
            value={v}
            set={V}
          />
        </>
      )}
      <Month date={date} set={set} available={days} />
      <b>
        {fmt(date)} · {durations[c]} min
      </b>
      <div className="slots">
        {loading
          ? "Checking availability…"
          : slots.length
            ? slots.map((t) => (
                <button
                  key={t}
                  className={t === start ? "primary" : "green"}
                  onClick={() => T(t)}
                >
                  {time(t)}
                </button>
              ))
            : "No matching slots. Choose a green date or change preferences."}
      </div>
      {start >= 0 && !loading && !slots.includes(start) && (
        <small>Unavailable time. Choose another slot above.</small>
      )}
      <button
        className="primary"
        disabled={loading || !slots.includes(start) || !name.trim()}
        onClick={() => send({ ...body, type: "Book" })}
      >
        Confirm {l.test ? "test" : l.id ? "reschedule" : "booking"}{" "}
        {slots.includes(start) && time(start)}
      </button>
    </div>
  );
}
export function Schedule({ s, open }: any) {
  const [date, set] = useState(day()),
    [mode, M] = useState(0),
    [vehicle, V] = useState(0),
    [pick, H] = useState(-1),
    [pref, P] = useState(-1);
  let personal = s.role === 2,
    rows = personal ? [0] : range(10),
    list = s.lessons.filter(
      (l) =>
        (pick === -1 || l.pickup === ["School", "Home"][pick]) &&
        (pref === -1 || l.i === pref),
    ),
    days = range(mode === 1 ? 7 : 1).map((i) => day(i, date));
  return (
    <Panel>
      <div className="tools">
        <button onClick={() => set(day())}>Today</button>
        <button
          aria-label="Previous"
          onClick={() => set(day(-days.length, date))}
        >
          <ChevronLeft />
        </button>
        <input
          aria-label="Schedule date"
          type="date"
          value={date}
          onChange={(e) => e.target.value && set(e.target.value)}
        />
        <button aria-label="Next" onClick={() => set(day(days.length, date))}>
          <ChevronRight />
        </button>
        <div className="tabs">
          {["Day", "Week", "Month"].map((a, i) => (
            <button
              className={mode === i ? "primary" : ""}
              key={a}
              onClick={() => M(i)}
            >
              {a}
            </button>
          ))}
        </div>
        {!personal && (
          <>
            <Select
              list={["Instructors", "Vehicles"]}
              value={vehicle}
              set={V}
            />
            <Select
              list={instructors}
              any="All instructors"
              value={pref}
              set={P}
            />
            <button
              className="primary"
              onClick={() => open("Book lesson", { date })}
            >
              <CalendarPlus />
              Book lesson
            </button>
            <button onClick={() => open("Block resource", { date })}>
              Block resource
            </button>
          </>
        )}
        <Select
          list={["School", "Home"]}
          any="All pickups"
          value={pick}
          set={H}
        />
      </div>
      {mode === 2 ? (
        <>
          <Month
            date={date}
            set={set}
            counts={(d) => list.filter((l) => l.date === d).length}
          />
          <button onClick={() => M(0)}>Open {fmt(date)}</button>
        </>
      ) : mode === 1 || personal ? (
        <div className="scroll">
          <div
            className="week"
            style={{
              gridTemplateColumns:
                "repeat(" + days.length + ",minmax(210px,1fr))",
            }}
          >
            {days.map((d) => (
              <div className="stack" key={d}>
                <b>{fmt(d)}</b>
                {list
                  .filter((l) => l.date === d)
                  .sort((a, b) => a.start - b.start)
                  .map((l) => (
                    <LessonCard key={l.id} {...{ l, open }} />
                  ))}
                {!list.some((l) => l.date === d) && "No lessons"}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <>
          <div className="tools legend">
            {["Two-wheeler", "Car", "Licence", "Refresher", "Extra"].map(
              (x, i) => (
                <span className={"c" + i} key={x}>
                  {x}
                </span>
              ),
            )}
            <small>White · Open to requests</small>
          </div>
          <div className="scroll">
            <div className="gridtime">
              <div className="lane">
                <b>Resource</b>
                <div className="hours">
                  {range(14).map((i) => (
                    <small key={i}>{time(360 + i * 60)}</small>
                  ))}
                </div>
              </div>
              {rows
                .filter((i) => vehicle || pref === -1 || i === pref)
                .map((i) => {
                  let ls = list.filter(
                      (l) => l.date === date && l[vehicle ? "v" : "i"] === i,
                    ),
                    block = s.blocks.find(
                      (b) =>
                        b.date === date &&
                        b.index === i &&
                        b.kind === (vehicle ? "Maintenance" : "Leave"),
                    );
                  return (
                    <div className="lane" key={i}>
                      <div>
                        <b>{vehicle ? cars[i] : instructors[i]}</b>
                        <small>
                          {ls.length} lessons ·{" "}
                          {ls.reduce((t, l) => t + durations[l.c], 0)} min
                        </small>
                      </div>
                      <div className="track">
                        {block ? (
                          <div className="blocked">{block.kind}</div>
                        ) : (
                          range(14).map((j) =>
                            j === 6 ? (
                              <span key={j}>Break</span>
                            ) : (
                              <button
                                aria-label={"Request " + time(360 + j * 60)}
                                key={j}
                                onClick={() =>
                                  open("Book lesson", {
                                    date,
                                    start: 360 + j * 60,
                                    [vehicle ? "v" : "pref"]: i,
                                    c: i >= 8 ? 0 : 1,
                                  })
                                }
                              />
                            ),
                          )
                        )}
                        {ls.map((l) => (
                          <button
                            title={l.name + " " + time(l.start)}
                            key={l.id}
                            style={{
                              left: (l.start - 360) / 8.4 + "%",
                              width: durations[l.c] / 8.4 + "%",
                            }}
                            className={"event c" + l.c}
                            onClick={() => open("Lesson", l)}
                          >
                            {time(l.start)}
                            <br />
                            {l.name}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
            </div>
          </div>
        </>
      )}
    </Panel>
  );
}
