# FirstGear — Driving School Management (Frontend)

Frontend application for **FirstGear**, a role-based driving school management workspace built with React, TypeScript, and Vite.

This `frontend` branch runs standalone using an in-memory demo `/api` middleware configured in `vite.config.mjs` and powered by `domain.ts`.

## Requirements

- **Node.js** with native TypeScript execution support (`--experimental-strip-types` and Vite `--configLoader native`, verified on Node `v24.14.0`)
- **npm**

## Getting Started

```bash
npm install
npm run dev
```

Vite binds to `http://127.0.0.1:5173` (or the next available port if `5173` is in use).

## Available Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Starts Vite dev server with `--configLoader native` and the in-memory `/api` middleware |
| `npm run build` | Runs `tsc --noEmit` and builds the production bundle into `dist/` |
| `npm test` | Runs domain unit tests via `node --experimental-strip-types test.mjs` (7 tests) |
| `node render.mjs` | Bundles `dash.tsx`, `schedule.tsx`, and `operations.tsx` with `rolldown` into `.checks/` and smoke-tests static SSR rendering across roles and views |

## Demo Sign-In & Roles

On the login screen, select any demo role and sign in with the shared demo password **`demo1234`** (pre-filled; state is stored in memory and resets when the server restarts):

| Role | Demo Account | Capabilities |
| --- | --- | --- |
| **Owner** | Megha Patel | KPI dashboard, revenue & course charts, full schedule, CRM enquiries, courses, RTO & licences, fleet, finance/GST receipts, payroll, settings, and audit log |
| **Office Staff** | Nina Shah | Enquiries, schedule, courses, RTO & licences, and finance (controlled by the **Staff editing** setting) |
| **Instructor** | Arjun Mehta | Personal teaching dashboard, daily timetable, QR attendance scanner (`FG:<lessonId>`), post-lesson skill logging, and leave/availability requests |
| **Learner** | Aanya Sharma | Course progress dashboard, slot booking/rescheduling/cancellation, attendance QR (`My QR`), RTO licence journey, and learning hub (road signs & 90-second practice exam) |
| **Parent** | Reema Sharma | Read-only learner dashboard and RTO & licences view (optional fee visibility via **Parent fee access** setting) |
| **Fleet Manager** | Ravi Joshi | Fleet utilisation, insurance/PUC/fitness dates, maintenance blocking, and fuel/service/usage logs |

## Project Structure

| File | Purpose |
| --- | --- |
| `index.html` | HTML entry point mounting `/main.tsx` |
| `main.tsx` | App shell, login screen, role-based navigation, modals, and notifications |
| `dash.tsx` | Owner analytics (`Owner`), instructor/learner/parent dashboards (`Personal`), feedback `History`, and QR `Scanner` |
| `schedule.tsx` | Slot availability `Booking`, day/week/month resource `Schedule`, and `LessonCard` |
| `operations.tsx` | Enquiry Kanban & trial calendar (`CRM`, `Lead`), theory `Hub`, and Courses / RTO / Fleet / Finance / Payroll / Settings (`Operations`) |
| `ui.tsx` | Reusable UI components (`Brand`, `Art`, `Panel`, `Modal`, `Ring`, `Meter`, `Select`, `Month`) and formatting helpers (`money`, `fmt`) |
| `domain.ts` | Seeded demo state (`seed`), role-scoped projections (`view`), resource conflict resolver (`find`), and state mutations (`change`) |
| `shared.ts` | Shared types (`Lesson`), roles, courses, CRM stages, instructors, vehicles, and date/time helpers |
| `client.ts` | `POST /api` fetch wrapper (`api`) storing the demo session key in `sessionStorage.fg` |
| `style.css` | Tailwind CSS v4 entry and application styles (`Inter` via `@fontsource-variable/inter`) |
| `vite.config.mjs` | Vite config with `@tailwindcss/vite` and `/api` demo middleware (`configureServer` / `configurePreviewServer`) |
| `test.mjs` | Node test suite for booking conflicts, role isolation, replacements, QR checks, CRM, and payments |
| `render.mjs` | SSR smoke-render verification script using `rolldown` and `react-dom/server` |
| `tsconfig.json` | TypeScript compiler configuration |

## Tech Stack

- **UI:** React 19, TypeScript, Tailwind CSS v4, `@fontsource-variable/inter`
- **Charts, Icons & QR:** `recharts`, `lucide-react`, `qrcode.react`
- **Tooling:** Vite 8 (with Rolldown)

## Backend Integration Notes

All frontend data fetches and mutations pass through `api()` in `client.ts` (`POST /api` with an `Authorization` header). For standalone frontend development, `vite.config.mjs` serves `/api` directly from `domain.ts`. When wiring this branch to the Odoo backend, replace or proxy `/api` in `vite.config.mjs` / `client.ts` and remove the in-memory `demo` plugin.
