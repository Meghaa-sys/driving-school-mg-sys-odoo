import { useState, useEffect, useRef } from "react";
import {
  Users,
  ContactRound,
  Wallet,
  IndianRupee,
  ArrowUpRight,
  CalendarDays,
  Plus,
  Download,
  ScanLine,
  Star,
  Car,
  ChevronRight,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { Panel, Ring, Meter, Art, money, Select, fmt } from "./ui";
import {
  instructors,
  courses,
  pupil,
  day,
  time,
  durations,
  range,
} from "./shared";
import { LessonCard, end } from "./schedule";
export const teaching = (ls) =>
  ls
    .filter((l) => l.done && l.verified && !l.test)
    .reduce((a, l) => a + durations[l.c], 0) / 60;
const colors = ["#8654d6", "#b39bef", "#f7ae54", "#50bfa0"];
export function Owner({ s, open, go }: any) {
  let [period, P] = useState(0);
  const data = [
    [284, 104, 186, 486500, 68500],
    [72, 26, 174, 123000, 28500],
    [812, 320, 234, 1425000, 94600],
  ][period];
  let metrics = [
    "Total enquiries",
    "Admissions",
    "Active learners",
    "Monthly revenue",
    "Outstanding dues",
  ].map((x, i) => [
    i === 3 && period ? "Revenue" : x,
    i > 2 ? money(data[i]) : data[i],
  ]);
  const chart = [24, 38, 31, 56, 47, 73, 61, 84, 72, 98]
    .map((v, i) => ({
      date: fmt(day(-Math.round(((9 - i) * [29, 6, 89][period]) / 9)))
        .split(", ")
        .pop(),
      Collections: Math.round((v * data[3]) / 584),
    }))
    .filter((_, i) => period !== 1 || i < 7);
  let ls = s.lessons.filter((l) => l.date === day());
  function csv() {
    let a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(
        [
          [
            "Metric,Value",
            ...metrics.map(([x, y]) => x + ',"' + y + '"'),
            ...chart.map((x) => '"' + x.date + '",' + x.Collections),
          ].join("\n"),
        ],
        { type: "text/csv" },
      ),
    );
    a.download = "FirstGear.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  }
  return (
    <>
      <div className="heading">
        <div>
          <h1>Welcome back, Megha</h1>
          <p>Here’s how your driving school is performing.</p>
        </div>
        <div className="tools">
          <Select
            list={["Last 30 days", "Last 7 days", "Last 90 days"]}
            value={period}
            set={P}
          />
          <button onClick={() => open("Export report", csv)}>
            <Download />
            Export
          </button>
          <button className="primary" onClick={() => open("Book lesson")}>
            <Plus />
            Book lesson
          </button>
        </div>
      </div>
      <div className="metrics">
        {metrics.map(([name, val], i) => {
          const Icon = [ContactRound, CalendarDays, Users, IndianRupee, Wallet][
            i
          ];
          return (
            <button
              key={i}
              onClick={() => go(i < 2 ? 2 : i === 2 ? 1 : 6)}
              className="panel metric"
            >
              <header>
                <i className={"c" + [1, 0, 2, 1, 3][i]}>
                  <Icon />
                </i>
                <ArrowUpRight />
              </header>
              <span>{name}</span>
              <strong>{val}</strong>
              <small>
                <b className={i === 4 ? "warn" : ""}>
                  {i === 4 ? "↓" : "↑"} {[12, 8, 14, 18, 6][i] + period}%
                </b>{" "}
                vs prior period
              </small>
            </button>
          );
        })}
      </div>
      <div className="split">
        <Panel title="Revenue trend" action={<small>● Collections</small>}>
          <ResponsiveContainer width="100%" height={245}>
            <AreaChart
              data={chart}
              margin={{ top: 14, right: 16, bottom: 0, left: 0 }}
            >
              <defs>
                <linearGradient id="rev" x1="0" y1="0" x2="0" y2="1">
                  <stop stopColor="#8654d6" stopOpacity=".32" />
                  <stop offset="100%" stopColor="#8654d6" stopOpacity=".01" />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                strokeDasharray="4"
                stroke="#eeeaf4"
              />
              <XAxis
                dataKey="date"
                axisLine={false}
                tickLine={false}
                minTickGap={22}
              />
              <YAxis
                tickFormatter={(n) => "₹" + Math.round(n / 1000) + "k"}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip formatter={money} />
              <Area
                type="monotone"
                dataKey="Collections"
                stroke="#8654d6"
                strokeWidth={3}
                fill="url(#rev)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Course distribution">
          <div className="donut">
            <PieChart width={170} height={170}>
              <Pie
                data={[48, 24, 18, 10].map((value, i) => ({
                  value,
                  name: courses[[1, 0, 2, 3][i]],
                }))}
                dataKey="value"
                innerRadius={56}
                outerRadius={78}
                paddingAngle={2}
              >
                {colors.map((c) => (
                  <Cell fill={c} key={c} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
            <strong>{data[2]}</strong>
          </div>
          <div className="pair">
            {[48, 24, 18, 10].map((v, i) => (
              <small key={v}>
                <b style={{ color: colors[i] }}>●</b> {courses[[1, 0, 2, 3][i]]}{" "}
                <b>{v}%</b>
              </small>
            ))}
          </div>
        </Panel>
      </div>
      <div className="cards">
        <Panel title="Enquiry conversion">
          {["Enquiries", "Contacted", "Trial completed", "Admissions"].map(
            (a, i) => (
              <div
                className="funnel"
                key={a}
                style={{ width: [100, 90, 80, 70][i] + "%" }}
              >
                {a} ·{" "}
                {
                  [
                    data[0],
                    Math.round(data[0] * 0.78),
                    Math.round(data[0] * 0.56),
                    data[1],
                  ][i]
                }
              </div>
            ),
          )}
        </Panel>
        <Panel title="School performance">
          {[
            "Attendance",
            "First-attempt pass",
            "Instructor utilisation",
            "Vehicle utilisation",
          ].map((x, i) => (
            <Meter key={x} label={x} n={[94, 86, 79, 73][i]} />
          ))}
        </Panel>
        <Panel
          title="Upcoming RTO tests"
          action={<button onClick={() => go(4)}>View all</button>}
        >
          {[
            ...s.lessons.filter((l) => l.test && l.date >= day()),
            ...[pupil, "Ankit Rao", "Ritika Das"].map((name, i) => ({
              name,
              date: day(i + 2),
              start: 600 + i * 30,
            })),
          ]
            .slice(0, 4)
            .map((l, i) => (
              <div className="row" key={i}>
                <i>
                  <CalendarDays />
                </i>
                <div>
                  <b>{l.name}</b>
                  <small>
                    {fmt(l.date)} · {time(l.start)}
                  </small>
                </div>
              </div>
            ))}
        </Panel>
        <Panel title="Instructor workload today">
          {instructors.map((x, i) => (
            <Meter
              label={x}
              key={x}
              n={Math.round(
                ls
                  .filter((l) => l.i === i)
                  .reduce((a, l) => a + durations[l.c], 0) / 4.8,
              )}
            />
          ))}
        </Panel>
        <Panel title="Needs attention">
          {[
            "4 pending ID documents",
            "2 learner licences expiring",
            "1 vehicle under maintenance",
          ].map((x, i) => (
            <button className="row" key={x} onClick={() => go(i === 2 ? 5 : 4)}>
              {x}
              <ChevronRight />
            </button>
          ))}
          <button onClick={() => open("Enquiry")}>+ Add enquiry</button>
        </Panel>
      </div>
    </>
  );
}
export function Personal({ s, open, go }: any) {
  let teacher = s.role === 2,
    student = s.role === 3,
    ls = s.lessons
      .slice()
      .sort((a, b) => a.date.localeCompare(b.date) || a.start - b.start),
    today = ls.filter((l) => l.date === day()),
    hours = teaching(today),
    now = new Date().getHours() * 60 + new Date().getMinutes(),
    up = ls.filter((l) => l.date > day() || (l.date === day() && end(l) > now)),
    week = teaching(
      ls.filter((l) => l.date >= day(-((new Date().getDay() + 6) % 7))),
    ),
    notes = s.notes.filter((n) => n.name === pupil);
  return (
    <>
      <div className="hero">
        <div>
          <small>
            {teacher
              ? "INSTRUCTOR 01"
              : student
                ? "CAR LEARNER"
                : "LINKED LEARNER · READ ONLY"}
          </small>
          <h1>
            {teacher ? "Hello, Arjun" : student ? "Welcome, Aanya" : pupil}
          </h1>
          <p>
            {teacher
              ? "Shift 06:00 – 15:00 · 60 min break"
              : "12 of 20 lessons completed · 8 remaining"}
          </p>
          {teacher ? (
            <button className="primary" onClick={() => open("Scan QR")}>
              <ScanLine />
              Scan attendance
            </button>
          ) : (
            student && (
              <div className="tools">
                <button className="primary" onClick={() => open("Book lesson")}>
                  Book lesson
                </button>
                <button onClick={() => open("My QR")}>My QR</button>
              </div>
            )
          )}
        </div>
        <Art />
      </div>
      <div className="cards">
        <Panel title={teacher ? "Teaching today" : "Course progress"}>
          <div className="row">
            <Ring
              value={teacher ? Math.round((hours / 8) * 100) : 60}
              label={teacher ? "verified" : "complete"}
            />
            <div>
              {teacher ? (
                <>
                  <b>{hours} / 8 h</b>
                  <p>{Math.max(0, 8 - hours)} h remaining</p>
                  <small>
                    {today.reduce((t, l) => t + durations[l.c], 0) / 60} h
                    scheduled
                  </small>
                </>
              ) : (
                <>
                  <b>{s.left ?? 6} unbooked</b>
                  <p>Attendance · 100%</p>
                  {s.fees != null && <small>{money(s.fees)} outstanding</small>}
                </>
              )}
            </div>
          </div>
          {teacher && (
            <Meter
              label={"Weekly teaching · " + week + " / 40 h"}
              n={Math.round(week * 2.5)}
            />
          )}
        </Panel>
        {up.slice(0, 2).map((l, i) => (
          <Panel
            key={l.id}
            title={
              (i
                ? "Following"
                : l.date === day() && l.start <= now
                  ? "Current"
                  : "Next") +
              " lesson · " +
              fmt(l.date)
            }
          >
            <LessonCard {...{ l, open }} />
          </Panel>
        ))}
      </div>
      {teacher ? (
        <div className="split">
          <Panel
            title={"Today’s timetable · " + today.length}
            action={<button onClick={() => go(1)}>Calendar</button>}
          >
            <div className="timeline">
              {today.map((l) => (
                <LessonCard key={l.id} {...{ l, open }} />
              ))}
            </div>
          </Panel>
          <Panel title="Quick actions">
            <div className="stack">
              {[
                "Log lesson",
                "Skill assessment",
                "Availability",
                "Leave request",
                "Report unavailability",
              ].map((x) => (
                <button key={x} onClick={() => open(x)}>
                  {x}
                  <ChevronRight />
                </button>
              ))}
              {s.logs.map((x, i) => (
                <p key={i}>
                  {x.type} · {x.text}
                </p>
              ))}
            </div>
          </Panel>
        </div>
      ) : (
        <div className="split">
          <Panel title="Skill progress">
            {["Clutch control", "Road awareness", "Parking", "Turning"].map(
              (x, i) => (
                <Meter
                  label={x}
                  key={x}
                  n={
                    notes.find((n) => n.skill === x)?.rating * 20 ||
                    [85, 75, 60, 70][i]
                  }
                />
              ),
            )}
          </Panel>
          <Panel title="Instructor feedback">
            <History notes={notes} />
          </Panel>
        </div>
      )}
      {!teacher && (
        <Panel title="Lesson history & bookings">
          <div className="cards">
            {ls.map((l) => (
              <div key={l.id}>
                <small>{fmt(l.date)}</small>
                <LessonCard {...{ l, open }} />
              </div>
            ))}
          </div>
        </Panel>
      )}
    </>
  );
}
export function History({ notes }: any) {
  return notes.length
    ? notes.map((n, i) => (
        <div className="note" key={i}>
          <b>
            {n.skill} · {n.rating}/5 {n.ready && "· Test ready"}
          </b>
          <p>{n.text}</p>
          <small>{n.date}</small>
        </div>
      ))
    : "No assessments yet";
}
export function Scanner({ send, l }: any) {
  let video = useRef<HTMLVideoElement>(null),
    [msg, M] = useState("Starting camera…");
  useEffect(() => {
    let stop = false,
      stream,
      timer;
    async function start() {
      try {
        const Detector = (window as any).BarcodeDetector;
        if (!Detector) throw Error("QR scanning unavailable in this browser.");
        let detector = new Detector({ formats: ["qr_code"] });
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
        });
        if (stop) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        video.current.srcObject = stream;
        await video.current.play();
        M("Centre the learner QR code");
        async function scan() {
          if (stop) return;
          try {
            let [result] = await detector.detect(video.current);
            if (result && !stop) {
              if (result.rawValue === "FG:" + l.id) {
                send({ type: "Scan", id: l.id, code: result.rawValue });
                return;
              }
              M("Wrong lesson QR");
            }
          } catch {}
          if (!stop) timer = setTimeout(scan, 400);
        }
        scan();
      } catch (e) {
        M(e.message + " Use the demo code below.");
      }
    }
    start();
    return () => {
      stop = true;
      clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [l.id]);
  return (
    <div className="stack">
      <video ref={video} playsInline muted />
      <p>{msg}</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send({
            type: "Scan",
            id: l.id,
            code: new FormData(e.currentTarget).get("code"),
          });
        }}
      >
        <input name="code" placeholder="Attendance code" required />
        <button>Verify</button>
      </form>
      <button
        onClick={() => send({ type: "Scan", id: l.id, code: "FG:" + l.id })}
      >
        Use sample QR · demo only
      </button>
    </div>
  );
}
