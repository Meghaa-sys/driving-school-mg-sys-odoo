import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  CalendarDays,
  Users,
  BookOpen,
  Car,
  Wallet,
  Settings,
  Bell,
  PanelLeft,
  LogOut,
  Menu,
  GraduationCap,
  IdCard,
  Coins,
  Star,
  ArrowRight,
  Eye,
  X,
  ChevronRight,
  ArrowLeft,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { api } from "./client";
import {
  instructors,
  cars,
  roles,
  pupil,
  day,
  time,
  courses,
  range,
} from "./shared";
import { Art, Brand, Modal, Panel, Select, money, fmt } from "./ui";
import { Owner, Personal, History, Scanner } from "./dash";
import { Booking, Schedule, LessonCard, end } from "./schedule";
import { CRM, Lead, Operations, Hub } from "./operations";
import "./style.css";
const labels = [
  "Dashboard",
  "Schedule",
  "Enquiries",
  "Courses",
  "RTO & licences",
  "Fleet",
  "Finance",
  "Payroll",
  "Settings",
  "Learning hub",
  "Notifications",
];
const icons = [
  LayoutDashboard,
  CalendarDays,
  Users,
  BookOpen,
  IdCard,
  Car,
  Wallet,
  Coins,
  Settings,
  GraduationCap,
  Bell,
];
const menus = [
  [0, 1, 2, 3, 4, 5, 6, 7, 8],
  [2, 1, 3, 4, 6],
  [0, 1],
  [0, 3, 4, 9],
  [0, 4],
  [5],
];
const users = [
  "Megha Patel",
  "Nina Shah",
  instructors[0],
  pupil,
  "Reema Sharma",
  "Ravi Joshi",
];
function Login({ login, error }: any) {
  let [role, R] = useState(0),
    [show, S] = useState(false);
  return (
    <div className="login">
      <aside>
        <Brand />
        <div>
          <h1>
            Every lesson.
            <br />
            One clear road ahead.
          </h1>
          <p>
            Manage your driving school from the first enquiry to the final test.
          </p>
        </div>
        <Art />
      </aside>
      <main>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            login({
              type: "Login",
              role,
              password: new FormData(e.currentTarget).get("password"),
            });
          }}
        >
          <div className="mobile">
            <Brand />
          </div>
          <small>FIRSTGEAR · DEMO WORKSPACE</small>
          <h1>Welcome back</h1>
          <p>Sign in with a sample profile to explore FirstGear.</p>
          <Select label="Demo role" value={role} set={R} list={roles} />
          <label>
            Account
            <input readOnly value={users[role]} />
          </label>
          <label>
            Password
            <div className="pass">
              <input
                type={show ? "text" : "password"}
                required
                name="password"
                defaultValue="demo1234"
                autoComplete="current-password"
              />
              <button
                type="button"
                aria-label="Show password"
                onClick={() => S(!show)}
              >
                <Eye />
              </button>
            </div>
          </label>
          <button className="primary">
            Sign in <ArrowRight />
          </button>
          <small>
            Shared demo password · demo1234
            <br />
            Fictional records only. Changes reset on server restart.
          </small>
          <p role="alert">{error}</p>
        </form>
      </main>
    </div>
  );
}
function Actions({ s, m, open, send, close }: any) {
  let { title: t, l } = m,
    r = s.role,
    office = r < 2;
  let list = s.lessons.filter(
      (x) => x.date === day() && !x.done && (t !== "Scan QR" || !x.verified),
    ),
    [index, I] = useState(0),
    [rating, R] = useState(4),
    [kind, K] = useState(l.maintenance || r === 5 ? 1 : 0),
    [resource, B] = useState(0);
  let lesson = l.id ? l : list[index];
  if (["Book lesson", "Reschedule", "Book test"].includes(t))
    return <Booking {...{ s, l, send }} />;
  if (t === "Enquiry") return <Lead {...{ l, send, open }} />;
  if (t === "Export report")
    return (
      <div className="tools">
        <button onClick={l}>Download CSV</button>
        <button onClick={() => window.print()}>Print / Save PDF</button>
      </div>
    );
  if (t === "Extra lesson")
    return (
      <button className="primary" onClick={() => send({ type: "Extra" })}>
        Add {money(s.prices[4])} to demo balance
      </button>
    );
  if (t === "Receipt") {
    let gst = s.gst ?? s.settings.gst ?? 18,
      net = (l.amount - l.gov) / (1 + gst / 100);
    return (
      <div className="stack">
        <h2>FirstGear · Demo GST invoice</h2>
        <p>
          {l.name} · {l.date} · {l.method}
        </p>
        <p>School fee ₹{net.toFixed(2)}</p>
        <p>
          GST ({gst}%) ₹{(l.amount - l.gov - net).toFixed(2)}
        </p>
        <p>Government fees {money(l.gov)}</p>
        <strong>Paid {money(l.amount)}</strong>
        <button onClick={() => window.print()}>Print / Save receipt PDF</button>
      </div>
    );
  }
  if (t === "Lesson")
    return (
      <div className="stack">
        <b>
          {fmt(l.date)} · {time(l.start)} – {time(end(l))}
        </b>
        <h2>{l.name}</h2>
        <p>
          {courses[l.c]} · {instructors[l.i]} · {cars[l.v]} · {l.pickup}
        </p>
        {!l.done && !l.verified && !l.test && (office || r === 3) && (
          <div className="tools">
            <button onClick={() => open("Reschedule", l)}>Reschedule</button>
            <button onClick={() => open("Cancel lesson", l)}>
              Cancel lesson
            </button>
          </div>
        )}
        {r === 2 && l.date === day() && !l.done && (
          <button
            onClick={() => open(l.verified ? "Log lesson" : "Scan QR", l)}
          >
            {l.verified ? "Log lesson" : "Scan QR"}
          </button>
        )}
        {r === 3 && !l.done && (
          <button onClick={() => open("My QR", l)}>Attendance QR</button>
        )}
        <History notes={s.notes.filter((n) => n.name === l.name)} />
      </div>
    );
  if (t === "Cancel lesson")
    return (
      <div className="stack">
        <p>
          {new Date(l.date + "T" + time(l.start)).getTime() - Date.now() <
          s.settings.cancel * 3600000
            ? "Within " +
              s.settings.cancel +
              " hours, one lesson entitlement will be consumed."
            : "Your entitlement will be restored."}
        </p>
        <button
          className="primary"
          onClick={() => send({ type: "Cancel", id: l.id })}
        >
          Confirm cancellation
        </button>
      </div>
    );
  if (["Scan QR", "My QR", "Log lesson", "Skill assessment"].includes(t))
    return !lesson ? (
      <p>No eligible lessons today.</p>
    ) : (
      <div className="stack">
        {!l.id && (
          <Select
            label="Today’s lesson"
            list={list.map((x) => time(x.start) + " · " + x.name)}
            value={index}
            set={I}
          />
        )}
        {t === "My QR" ? (
          <>
            <QRCodeSVG size={200} value={"FG:" + lesson.id} />
            <small>FG:{lesson.id}</small>
          </>
        ) : t === "Scan QR" ? (
          <Scanner l={lesson} send={send} />
        ) : (
          <>
            <History notes={s.notes.filter((n) => n.name === lesson.name)} />
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                send({
                  type: "Log",
                  id: lesson.id,
                  rating,
                  ...Object.fromEntries(new FormData(e.currentTarget)),
                });
              }}
            >
              <select aria-label="Skill" name="skill">
                {["Clutch control", "Road awareness", "Parking", "Turning"].map(
                  (x) => (
                    <option key={x}>{x}</option>
                  ),
                )}
              </select>
              <div className="tools">
                {range(5).map((i) => (
                  <button
                    type="button"
                    aria-label={i + 1 + " stars"}
                    key={i}
                    onClick={() => R(i + 1)}
                  >
                    <Star fill={i < rating ? "orange" : "white"} />
                  </button>
                ))}
              </div>
              <textarea
                name="text"
                required
                placeholder="Post-lesson feedback"
              />
              <label>
                <input name="ready" type="checkbox" /> Test ready
              </label>
              <button className="primary">Complete & save</button>
            </form>
          </>
        )}
      </div>
    );
  if (["Block resource", "Report unavailability"].includes(t))
    return (
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          send({
            type: kind ? "Maintenance" : "Leave",
            date: new FormData(e.currentTarget).get("date"),
            index: resource,
          });
        }}
      >
        {office && (
          <Select
            label="Reason"
            list={["Instructor leave", "Vehicle maintenance"]}
            value={kind}
            set={K}
          />
        )}
        {r !== 2 && (
          <Select
            label="Resource"
            list={kind ? cars : instructors}
            value={resource}
            set={B}
          />
        )}
        <input
          aria-label="Date"
          type="date"
          required
          min={day()}
          name="date"
          defaultValue={l.date || day()}
        />
        <p>
          Full day block. Affected lessons will move only if every assignment is
          available.
        </p>
        <button className="primary">Check & reassign</button>
      </form>
    );
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        let a: any = Object.fromEntries(new FormData(e.currentTarget));
        if (t === "Payment") {
          a.amount = +a.amount;
          a.gov = +a.gov;
        }
        send({ ...a, type: t, car: l.car });
      }}
    >
      {t === "Payment" ? (
        <>
          <label>
            Learner
            <input name="name" defaultValue={l.name || pupil} required />
          </label>
          <label>
            Amount received · ₹
            <input
              type="number"
              min="1"
              name="amount"
              required
              defaultValue={l.name ? undefined : s.fees}
            />
          </label>
          <label>
            Included government fees
            <input type="number" min="0" name="gov" defaultValue="0" required />
          </label>
          <select aria-label="Method" name="method">
            <option>UPI</option>
            <option>Cash</option>
            <option>Card</option>
          </select>
        </>
      ) : t === "Licence" ? (
        <>
          <input name="name" value={l.name} readOnly />
          <input
            required
            placeholder="Learner licence number"
            name="number"
            defaultValue={l.number}
          />
          <label>
            Issue date
            <input required type="date" name="issue" defaultValue={l.issue} />
          </label>
          <input
            required
            placeholder="Document status"
            name="docs"
            defaultValue={l.docs}
          />
          <select
            name="result"
            aria-label="Test result"
            defaultValue={l.result}
          >
            <option>Pending</option>
            <option>Pass</option>
            <option>Fail</option>
          </select>
        </>
      ) : (
        <>
          <p>{l.car || t}</p>
          {t === "Approval" && (
            <select name="decision" aria-label="Decision">
              <option>Requested</option>
              {r === 0 && (
                <>
                  <option>Approved</option>
                  <option>Declined</option>
                </>
              )}
            </select>
          )}
          <textarea
            placeholder={
              t === "Approval"
                ? "Refund or discount, amount and reason"
                : "Date, time and details"
            }
            name="text"
            required
          />
        </>
      )}
      <button className="primary">Save demo record</button>
    </form>
  );
}
function App() {
  let [s, S] = useState<any>(null),
    [busy, Z] = useState(!!sessionStorage.fg),
    [p, P] = useState(0),
    [m, M] = useState<any>(),
    [error, E] = useState(""),
    [toast, T] = useState(""),
    [mini, A] = useState(false),
    [mobile, B] = useState(false);
  function close() {
    M(null);
    E("");
  }
  function open(title, l = {}) {
    E("");
    M({ title, l });
  }
  function go(n) {
    P(n);
    B(false);
    close();
    window.scrollTo(0, 0);
  }
  async function send(a) {
    E("");
    try {
      let x = await api(a);
      if (a.type === "Logout") {
        sessionStorage.removeItem("fg");
        S(null);
        B(false);
        return;
      }
      S(x);
      close();
      if (["Login", "Read"].includes(a.type)) go(menus[x.role][0]);
      else {
        T(
          a.type === "Scan"
            ? "Attendance verified · demo"
            : x.alerts.length > s.alerts.length && x.role < 2
              ? x.alerts[0].text
              : "Saved to demo workspace",
        );
        setTimeout(() => T(""), 5000);
      }
    } catch (e) {
      E(e.message);
    } finally {
      Z(false);
    }
  }
  useEffect(() => {
    if (sessionStorage.fg) send({ type: "Read" });
  }, []);
  if (busy) return <div className="skeleton" />;
  if (!s) return <Login login={send} error={error} />;
  let r = s.role,
    props = { s, p, open, go, send },
    notifications = [
      ...s.alerts.map((a) => a.text),
      ...s.lessons
        .filter((l) => l.date >= day() && !l.done)
        .slice(0, 3)
        .map(
          (l) =>
            (l.test ? "RTO" : "Lesson") +
            " · " +
            l.name +
            " · " +
            l.date +
            " " +
            time(l.start),
        ),
      ...s.leads
        .filter((l) => l.follow <= day())
        .map((l) => "Follow up · " + l.name),
      ...(s.fees ? ["Payment due · " + money(s.fees)] : []),
      ...([0, 1, 3, 4].includes(r)
        ? [
            "Missing address proof · " + pupil,
            "Learner licence · check expiry in RTO",
          ]
        : []),
      ...s.blocks.map((b) => b.kind + " · " + b.date),
    ];
  return (
    <div className={"app " + (mini ? "mini " : "") + (mobile ? "shown" : "")}>
      {mobile && (
        <button
          aria-label="Dismiss menu"
          className="shade"
          onClick={() => B(false)}
        />
      )}
      <aside>
        <Brand />
        <small>WORKSPACE</small>
        {menus[r].map((n) => {
          let Icon = icons[n];
          return (
            <button
              key={n}
              title={labels[n]}
              className={n === p ? "active" : ""}
              onClick={() => go(n)}
            >
              <Icon />
              <span>{labels[n]}</span>
            </button>
          );
        })}
        <div className="bottom">
          <button onClick={() => go(10)} title="Notifications">
            <Bell />
            <span>Notifications</span>
          </button>
          <button onClick={() => send({ type: "Logout" })} title="Sign out">
            <LogOut />
            <span>Sign out</span>
          </button>
        </div>
      </aside>
      <main>
        <nav>
          <button
            aria-label="Toggle sidebar"
            onClick={() => (innerWidth < 851 ? B(!mobile) : A(!mini))}
          >
            <PanelLeft />
          </button>
          <b>{labels[p]}</b>
          <small className="badge">Demo data</small>
          <button aria-label="Notifications" onClick={() => go(10)}>
            <Bell />
          </button>
          <i>
            {users[r]
              .split(" ")
              .map((x) => x[0])
              .join("")}
          </i>
          <div>
            <b>{users[r]}</b>
            <small>{roles[r]}</small>
          </div>
        </nav>
        <article>
          {p !== 0 && <h1>{labels[p]}</h1>}
          {error && !m && <p role="alert">{error}</p>}
          {p === 0 ? (
            r === 0 ? (
              <Owner {...props} />
            ) : (
              <Personal {...props} />
            )
          ) : p === 1 ? (
            <Schedule {...props} />
          ) : p === 2 ? (
            <CRM {...props} />
          ) : p === 9 ? (
            <Hub {...props} />
          ) : p === 10 ? (
            <Panel>
              {notifications.length
                ? notifications.map((x, i) => (
                    <div className="row" key={i}>
                      <Bell />
                      {x}
                    </div>
                  ))
                : "All caught up"}
            </Panel>
          ) : (
            <Operations key={p} {...props} />
          )}
        </article>
      </main>
      {m && (
        <Modal key={m.title} title={m.title} close={close}>
          <Actions {...{ ...props, m, close }} />
          {error && <p role="alert">{error}</p>}
        </Modal>
      )}
      {toast && <div role="status">{toast}</div>}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
