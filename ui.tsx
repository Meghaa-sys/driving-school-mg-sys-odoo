import { useEffect, useRef } from "react";
import { X, ChevronLeft, ChevronRight, Gauge } from "lucide-react";
import { day, range } from "./shared";
export const money = (n: number) => "₹" + n.toLocaleString("en-IN");
export const fmt = (d: string) =>
  new Date(d + "T12:00").toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    weekday: "short",
  });
export function Brand() {
  return (
    <div className="brand">
      <Gauge size={34} />{" "}
      <span>
        First<b>Gear</b>
      </span>
    </div>
  );
}
export function Art() {
  return (
    <svg aria-hidden viewBox="0 0 420 205" className="art">
      <circle cx="260" cy="95" r="87" fill="#ffffff66" />
      <path fill="#b39bef" d="M0 160Q90 32 184 108T420 57V190H0" />
      {[32, 65, 94, 145, 280, 318, 362].map((x, i) => (
        <path
          key={x}
          d={"M" + x + " 160v-" + (60 + (i % 3) * 21) + "h28V160"}
          fill="#a186dd"
        />
      ))}
      <path fill="#533c80" d="M0 185L420 141V205H0" />
      <path
        stroke="white"
        strokeDasharray="31 18"
        strokeWidth="3"
        d="M0 199L420 166"
      />
      <g stroke="#442968" strokeWidth="3">
        <path d="M340 153V56" />
        <circle
          cx="340"
          cy="52"
          r="23"
          fill="white"
          stroke="#dc5264"
          strokeWidth="6"
        />
        <text
          x="328"
          y="59"
          stroke="none"
          fontWeight="800"
          fontSize="20"
          fill="#392853"
        >
          40
        </text>
      </g>
      <ellipse
        cx="199"
        cy="174"
        rx="136"
        ry="12"
        fill="#291641"
        opacity=".42"
      />
      <path
        fill="#8351da"
        stroke="#44246b"
        strokeWidth="3"
        d="M67 157L74 122Q77 113 100 109L139 70Q149 63 213 64Q231 65 264 103L304 114Q324 118 325 157L314 165H79Z"
      />
      <path
        fill="#352354"
        d="M116 107L148 75H179V106ZM188 75H216Q225 76 250 104H188Z"
      />
      <path fill="#c5a6ff" d="M80 117L256 111L313 122L242 129Z" />
      <path fill="#371f55" d="M246 140H320L314 158H251Z" />
      <path stroke="#fff" strokeWidth="7" d="M223 132l24 3M309 130l11 -2" />
      {[117, 214, 297].map((x) => (
        <g key={x}>
          <circle cx={x} cy="161" r="21" fill="#251636" />
          <circle cx={x} cy="161" r="12" fill="#dfd5f8" />
          <circle cx={x} cy="161" r="6" fill="#79639d" />
        </g>
      ))}
      <rect x="155" y="39" width="42" height="25" rx="5" fill="white" />
      <text x="170" y="59" fill="#dc5264" fontSize="21" fontWeight="800">
        L
      </text>
    </svg>
  );
}
export function Panel({ title, action, children, className = "" }: any) {
  return (
    <section className={"panel " + className}>
      {title && (
        <header>
          <h2>{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
export function Modal({ title, children, close }: any) {
  let ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close}>
      <header>
        <h2>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  );
}
export function Ring({ value, label }: any) {
  return (
    <div
      className="ring"
      style={{ background: "conic-gradient(#8654d6 " + value + "%,#ede7fa 0)" }}
    >
      <div>
        <strong>{value}%</strong>
        <small>{label}</small>
      </div>
    </div>
  );
}
export function Meter({ label, n }: any) {
  return (
    <div className="meter">
      <header>
        {label}
        <b>{n}%</b>
      </header>
      <progress max="100" value={n} />
    </div>
  );
}
export function Select({ list, value, set, label, any }: any) {
  return (
    <label>
      {label}
      <select
        aria-label={label || "Filter"}
        value={value}
        onChange={(e) => set(+e.target.value)}
      >
        {any && <option value={-1}>{any}</option>}
        {list.map((x, i) => (
          <option key={i} value={i}>
            {x}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Month({ date, set, counts, available }: any) {
  let start = date.slice(0, 8) + "01",
    first = new Date(start + "T12:00"),
    offset = first.getDay();
  return (
    <div>
      <header>
        <button aria-label="Previous month" onClick={() => set(day(-1, start))}>
          <ChevronLeft />
        </button>
        <b>
          {first.toLocaleDateString("en", { month: "long", year: "numeric" })}
        </b>
        <button
          aria-label="Next month"
          onClick={() => set(day(32, start).slice(0, 8) + "01")}
        >
          <ChevronRight />
        </button>
      </header>
      <div className="month">
        {"SMTWTFS".split("").map((c, i) => (
          <small key={i}>{c}</small>
        ))}
        {range(42).map((i) => {
          let d = day(i - offset, start);
          return d.slice(0, 7) !== start.slice(0, 7) ? (
            <span key={i} />
          ) : (
            <button
              key={i}
              className={
                d === date ? "primary" : available?.includes(d) ? "green" : ""
              }
              onClick={() => set(d)}
            >
              {+d.slice(-2)}
              {counts && <small>{counts(d) || "–"}</small>}
            </button>
          );
        })}
      </div>
    </div>
  );
}
