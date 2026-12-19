export const instructors = [
  "Arjun Mehta",
  "Neha Shah",
  "Kabir Singh",
  "Priya Nair",
  "Vikram Rao",
  "Anita Das",
  "Dev Patel",
  "Riya Jain",
  "Sameer Ali",
  "Kiran Roy",
];
export const cars = instructors.map(
  (_, i) =>
    [
      "Swift",
      "i20",
      "Baleno",
      "Amaze",
      "Punch",
      "City",
      "Alto",
      "Venue",
      "Activa",
      "Jupiter",
    ][i] +
    " · MH12 AB " +
    (4281 + i),
);
export const roles = [
  "Owner",
  "Office Staff",
  "Instructor",
  "Learner",
  "Parent",
  "Fleet Manager",
];
export const courses = [
  "Two-Wheeler",
  "Car Learner",
  "Car + Licence",
  "Refresher",
  "Extra lesson",
];
export const stages = [
  "New",
  "Contacted",
  "Trial Scheduled",
  "Trial Done",
  "Enrolled",
  "Lost",
];
export const day = (offset = 0, d = new Date().toLocaleDateString("sv-SE")) => {
  let date = new Date(d + "T12:00");
  date.setDate(date.getDate() + offset);
  return date.toLocaleDateString("sv-SE");
};
export const time = (m: number) =>
  String(Math.floor(m / 60)).padStart(2, "0") +
  ":" +
  String(m % 60).padStart(2, "0");
export const range = (n: number) => Array.from({ length: n }, (_, i) => i);
export const durations = [30, 45, 45, 60, 45];
export const pupil = "Aanya Sharma";
export type Lesson = {
  id: string;
  date: string;
  start: number;
  i: number;
  v: number;
  c: number;
  name: string;
  pickup: string;
  pref: number;
  verified?: boolean;
  done?: boolean;
  test?: boolean;
};
