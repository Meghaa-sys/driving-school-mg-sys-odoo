import { useEffect, useState } from "react";
import {
  Plus,
  Car,
  Bike,
  Phone,
  Clock,
  Octagon,
  TriangleAlert,
} from "lucide-react";
import { Panel, Select, Art, Month, Meter, money, fmt } from "./ui";
import {
  courses,
  cars,
  instructors,
  pupil,
  stages,
  day,
  time,
  durations,
} from "./shared";
import { teaching } from "./dash";
export function CRM({ s, open, send }: any) {
  let [q, Q] = useState(""),
    [source, F] = useState(-1),
    [date, D] = useState(day()),
    [calendar, C] = useState(false),
    sources = ["Phone", "Walk-in", "WhatsApp"];
  const leads = s.leads.filter(
    (l) =>
      (l.name + l.phone).toLowerCase().includes(q.toLowerCase()) &&
      (source < 0 || sources[source] === l.source),
  );
  return (
    <>
      <div className="tools">
        <input
          placeholder="Search name or phone"
          value={q}
          onChange={(e) => Q(e.target.value)}
        />
        <Select list={sources} any="All sources" value={source} set={F} />
        <button onClick={() => C(!calendar)}>
          {calendar ? "Pipeline" : "Trial calendar"}
        </button>
        <button className="primary" onClick={() => open("Enquiry")}>
          <Plus />
          Add enquiry
        </button>
      </div>
      {calendar && (
        <Panel>
          <Month
            date={date}
            set={D}
            counts={(d) => leads.filter((l) => l.trial?.startsWith(d)).length}
          />
          <b>Trials on {fmt(date)}</b>
        </Panel>
      )}
      <div className="board">
        {stages.map((stage, i) => {
          let list = leads.filter(
            (l) => l.stage === i && (!calendar || l.trial?.startsWith(date)),
          );
          return (
            <div
              key={i}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                let id = e.dataTransfer.getData("text");
                if (leads.some((l) => l.id === id))
                  send({ type: "Lead", id, data: { stage: i } });
              }}
            >
              <h3>
                {stage} · {list.length}
              </h3>
              {list.map((l) => (
                <button
                  key={l.id}
                  draggable
                  onDragStart={(e) => e.dataTransfer.setData("text", l.id)}
                  className="panel stack"
                  onClick={() => open("Enquiry", l)}
                >
                  <b>{l.name}</b>
                  <small>
                    {l.source} · {courses[l.c]}
                  </small>
                  <span>
                    <Phone size={14} /> {l.phone}
                  </span>
                  <small>
                    <Clock size={14} /> {l.trial?.replace("T", " ") || l.follow}
                  </small>
                </button>
              ))}
              {!list.length && <small>No enquiries</small>}
            </div>
          );
        })}
      </div>
    </>
  );
}
export function Lead({ l, send, open }: any) {
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        let data: any = Object.fromEntries(new FormData(e.currentTarget));
        data.doc = data.doc.name || l.doc;
        data.c = +data.c;
        data.stage = +data.stage;
        send({ type: "Lead", id: l.id, data });
      }}
    >
      <label>
        Name
        <input name="name" required defaultValue={l.name} />
      </label>
      <div className="pair">
        <label>
          Phone
          <input
            type="tel"
            name="phone"
            pattern="[0-9]{10}"
            required
            defaultValue={l.phone}
          />
        </label>
        <label>
          Source
          <select name="source" defaultValue={l.source}>
            {["Phone", "Walk-in", "WhatsApp"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        {[stages, courses].map((list, i) => (
          <label key={i}>
            {i ? "Course" : "Stage"}
            <select
              name={i ? "c" : "stage"}
              defaultValue={i ? (l.c ?? 1) : l.stage}
            >
              {list.map((x, j) => (
                <option value={j} key={x}>
                  {x}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Follow-up
          <input type="date" name="follow" defaultValue={l.follow || day()} />
        </label>
        <label>
          Trial
          <input type="datetime-local" name="trial" defaultValue={l.trial} />
        </label>
      </div>
      <details>
        <summary>Admission details</summary>
        <div className="stack">
          <label>
            Emergency contact
            <input name="emergency" defaultValue={l.emergency} />
          </label>
          <label>
            ID document · filename only {l.doc}
            <input name="doc" type="file" accept="image/*,.pdf" />
          </label>
          <label>
            Verification
            <select name="check" defaultValue={l.check}>
              <option>Pending</option>
              <option>Verified</option>
            </select>
          </label>
          <label>
            Typed signature
            <input name="signature" defaultValue={l.signature} />
          </label>
        </div>
      </details>
      <button className="primary">Save enquiry</button>
      {l.id && (
        <>
          <button
            type="button"
            onClick={() => send({ type: "Lead", id: l.id, data: { stage: 4 } })}
          >
            Convert to enrolment
          </button>
          <button type="button" onClick={() => open("Payment", l)}>
            Collect payment
          </button>
        </>
      )}
    </form>
  );
}
const questions = [
  [
    "What does STOP mean?",
    "Come to a complete stop",
    "Slow slightly",
    "Sound horn",
    0,
  ],
  [
    "Before changing lanes?",
    "Accelerate",
    "Check mirrors, signal and check blind spot",
    "Brake sharply",
    1,
  ],
  [
    "A triangular warning sign indicates…",
    "Parking",
    "A hazard ahead",
    "End of route",
    1,
  ],
];
export function Hub({ s, send }: any) {
  let [seconds, T] = useState(-1),
    [index, I] = useState(0),
    [answers, A] = useState<number[]>([]),
    q = questions[index];
  function finish() {
    T(-1);
    send({
      type: "Quiz",
      score: questions.filter((x, i) => answers[i] === x[4]).length,
    });
  }
  useEffect(() => {
    if (seconds === 0) finish();
    if (seconds > 0) {
      let id = setTimeout(() => T(seconds - 1), 1000);
      return () => clearTimeout(id);
    }
  }, [seconds]);
  return (
    <div className="cards">
      <Panel title="Road signs">
        <Octagon color="#dc5264" size={54} />
        <p>STOP · Stop completely before proceeding.</p>
        <TriangleAlert color="#c28514" size={54} />
        <p>Warning · Slow down and check for hazards.</p>
      </Panel>
      <Panel title="Practice exam">
        {seconds < 0 ? (
          <button
            className="primary"
            onClick={() => {
              I(0);
              A([]);
              T(90);
            }}
          >
            Start · 90 seconds
          </button>
        ) : (
          <div className="stack">
            <b>
              {seconds}s · {q[0]}
            </b>
            {q.slice(1, 4).map((a, i) => (
              <button
                key={i}
                className={answers[index] === i ? "primary" : ""}
                onClick={() => {
                  let b = answers.slice();
                  b[index] = i;
                  A(b);
                }}
              >
                {a}
              </button>
            ))}
            <div className="tools">
              {questions.map((_, i) => (
                <button key={i} onClick={() => I(i)}>
                  {i + 1}
                </button>
              ))}
            </div>
            <button onClick={finish}>Submit</button>
          </div>
        )}
      </Panel>
      <Panel title="Exam history">
        {s.quiz.length
          ? s.quiz.map((n, i) => (
              <p key={i}>
                {!i ? "Latest" : "Previous"} · {n}/3
              </p>
            ))
          : "No attempts yet"}
      </Panel>
    </div>
  );
}
export function Operations({ s, p, open, send }: any) {
  let [date, D] = useState(day()),
    [name, N] = useState(pupil);
  let office = s.role < 2,
    lic = s.logs.find((x) => x.type === "Licence" && x.name === name),
    issue = lic?.issue || day(-25),
    expiry = new Date(issue + "T12:00");
  expiry.setMonth(expiry.getMonth() + 6);
  let eligible = day(30, issue),
    tests = s.lessons.filter((l) => l.test && l.name === name);
  if (p === 3)
    return (
      <div className="cards">
        {courses.map((x, i) => (
          <Panel key={x} title={x}>
            <Art />
            <h2>{money(s.prices[i])}</h2>
            <p>
              {
                [
                  "10 lessons · Scooter",
                  "20 lessons · Home pickup, theory & 4 simulator sessions",
                  "20 car lessons · Licence assistance included",
                  "60 min · Hourly coaching",
                  "45 min · Additional practice",
                ][i]
              }
            </p>
            {office ? (
              <button onClick={() => open("Enquiry", { c: i })}>
                New enquiry
              </button>
            ) : (
              s.role === 3 &&
              i === 4 && (
                <button onClick={() => open("Extra lesson")}>
                  Purchase extra
                </button>
              )
            )}
          </Panel>
        ))}
      </div>
    );
  if (p === 4)
    return (
      <div className="split">
        <Panel title="Licence journey">
          {office && (
            <select
              aria-label="Learner"
              value={name}
              onChange={(e) => N(e.target.value)}
            >
              {[...new Set<string>([pupil, ...s.leads.map((l) => l.name)])].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          )}
          <div className="timeline">
            {[
              "Documents",
              "Application",
              "Learner Licence",
              "30-day waiting period",
              "Test eligible · " + eligible,
              "RTO test · " + (lic?.result || "Pending"),
              "Driving Licence",
            ].map((x, i) => (
              <p
                className={
                  i < 4 ||
                  (i === 4 && day() >= eligible) ||
                  lic?.result === "Pass"
                    ? "green"
                    : ""
                }
                key={x}
              >
                {x}
              </p>
            ))}
          </div>
          <p>
            {lic?.number || "MH12/LL/62841"} · Issued {issue}
          </p>
          <p>
            Expires {expiry.toLocaleDateString()} ·{" "}
            {Math.ceil((+expiry - Date.now()) / 86400000)} days left
          </p>
          <p>{lic?.docs || "Address proof pending"}</p>
          {office && (
            <button onClick={() => open("Licence", { ...lic, name, issue })}>
              Update documents & result
            </button>
          )}
        </Panel>
        <Panel title="RTO appointments">
          <Month
            date={date}
            set={D}
            counts={(d) => tests.filter((l) => l.date === d).length}
          />
          {tests.map((l) => (
            <p key={l.id}>
              {l.date} · {time(l.start)} · {cars[l.v]}
            </p>
          ))}
          {office && (
            <button
              className="primary"
              disabled={date < eligible}
              onClick={() => open("Book test", { name, test: true, date })}
            >
              {lic?.result === "Fail" ? "Reserve retest" : "Reserve test"} ·{" "}
              {fmt(date)}
            </button>
          )}
        </Panel>
      </div>
    );
  if (p === 5)
    return (
      <>
        <div className="tools">
          <input
            aria-label="Fleet date"
            type="date"
            value={date}
            onChange={(e) => D(e.target.value)}
          />
          <button
            onClick={() => open("Block resource", { date, maintenance: true })}
          >
            Schedule maintenance
          </button>
        </div>
        <div className="cards">
          {cars.map((car, i) => {
            let ls = s.lessons.filter((l) => l.date === date && l.v === i),
              blocked = s.blocks.some(
                (b) =>
                  b.kind === "Maintenance" && b.index === i && b.date === date,
              );
            return (
              <Panel key={car} title={car}>
                {i < 8 ? <Art /> : <Bike size={85} />}
                <b>
                  {i < 8 ? "Car" : "Two-wheeler"} ·{" "}
                  {blocked
                    ? "Maintenance"
                    : ls.length
                      ? "Partly booked"
                      : "Available"}
                </b>
                <p>
                  {ls.length} bookings ·{" "}
                  {[...new Set(ls.map((l) => instructors[l.i]))].join(", ")}
                </p>
                <Meter
                  label="Utilisation"
                  n={Math.round(
                    ls.reduce((a, l) => a + durations[l.c], 0) / 8.4,
                  )}
                />
                <small>
                  Insurance {day(61 + i)} · PUC {day(12 + i)} · Fitness{" "}
                  {day(114 + i)}
                </small>
                <p>
                  Service {day(-20 - i)} · ₹{82 + i}/lesson
                </p>
                {s.logs
                  .filter((x) => x.car === car)
                  .map((x, j) => (
                    <p key={j}>
                      {x.type} · {x.text}
                    </p>
                  ))}
                <div className="tools">
                  {["Service", "Fuel", "Usage"].map((x) => (
                    <button key={x} onClick={() => open(x, { car })}>
                      {x}
                    </button>
                  ))}
                </div>
              </Panel>
            );
          })}
        </div>
      </>
    );
  if (p === 6)
    return (
      <>
        <div className="cards">
          <Panel title="Total collections">
            <h1>{money(s.payments.reduce((a, x) => a + x.amount, 0))}</h1>
          </Panel>
          <Panel title={pupil + " · Outstanding"}>
            <h1>{money(s.fees)}</h1>
          </Panel>
          <Panel title="Transactions">
            <div className="tools">
              <button className="primary" onClick={() => open("Payment")}>
                Collect
              </button>
              <button onClick={() => open("Approval")}>
                Refund / discount
              </button>
            </div>
          </Panel>
        </div>
        <Panel title="Payment history">
          {s.payments.map((x, i) => (
            <button key={i} className="row" onClick={() => open("Receipt", x)}>
              {x.date} · {x.name} · {x.method} · {money(x.amount)}{" "}
              <b>GST invoice</b>
            </button>
          ))}
          {s.logs
            .filter((x) => x.type === "Approval")
            .map((x, i) => (
              <p key={i}>
                {x.decision} · {x.text}
              </p>
            ))}
        </Panel>
      </>
    );
  if (p === 7)
    return (
      <Panel title="Verified teaching · Current schedule">
        {instructors.map((x, i) => {
          let h = teaching(s.lessons.filter((l) => l.i === i)),
            rate = 250 + i * 10;
          return (
            <div className="row" key={x}>
              <b>{x}</b>
              <span>
                {h} h × {money(rate)} · Incentive ₹500 · Deduction ₹100
              </span>
              <b>{money(h * rate + 400)}</b>
            </div>
          );
        })}
      </Panel>
    );
  return (
    <div className="split">
      <Panel title="School settings">
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            let f = new FormData(e.currentTarget);
            send({
              type: "Settings",
              prices: courses.map((x) => +f.get(x)),
              settings: {
                gst: +f.get("gst"),
                open: +f.get("open"),
                close: +f.get("close"),
                cancel: +f.get("cancel"),
                staff: f.has("staff"),
                parent: f.has("parent"),
              },
            });
          }}
        >
          {courses.map((x, i) => (
            <label key={x}>
              {x} · ₹
              <input
                type="number"
                required
                min="1"
                name={x}
                defaultValue={s.prices[i]}
              />
            </label>
          ))}
          {Object.entries({
            gst: "GST %",
            open: "Opening hour",
            close: "Closing hour",
            cancel: "Late cancellation hours",
          }).map(([k, v]) => (
            <label key={k}>
              {v}
              <input
                required
                name={k}
                defaultValue={s.settings[k]}
                type="number"
                min={["open", "close"].includes(k) ? 6 : 0}
                max={["open", "close"].includes(k) ? 20 : 100}
              />
            </label>
          ))}
          <label>
            <input
              type="checkbox"
              name="staff"
              defaultChecked={s.settings.staff}
            />{" "}
            Staff editing
          </label>
          <label>
            <input
              type="checkbox"
              name="parent"
              defaultChecked={s.settings.parent}
            />{" "}
            Parent fee access
          </label>
          <button className="primary">Save settings</button>
        </form>
      </Panel>
      <Panel title="Audit log">
        {s.audit.length
          ? s.audit.map((x, i) => <p key={i}>{x}</p>)
          : "No changes yet"}
      </Panel>
    </div>
  );
}
