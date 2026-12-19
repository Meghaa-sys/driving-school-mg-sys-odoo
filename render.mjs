import { rolldown } from "rolldown";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { view, seed } from "./domain.ts";
let bundle = await rolldown({
  input: ["dash.tsx", "schedule.tsx", "operations.tsx"],
  external: ["react", "react/jsx-runtime", "lucide-react", "recharts"],
  transform: { jsx: "react-jsx" },
});
await bundle.write({ dir: ".checks", format: "esm" });
await bundle.close();
let db = seed();
for (let [file, component, r, p] of [
  ["dash", "Owner", 0],
  ["dash", "Personal", 2],
  ["dash", "Personal", 3],
  ["dash", "Personal", 4],
  ["schedule", "Schedule", 0],
  ["schedule", "Booking", 3],
  ["operations", "CRM", 1],
  ["operations", "Hub", 3],
  ...[3, 4, 5, 6, 7, 8].map((p) => ["operations", "Operations", 0, p]),
]) {
  let module = await import("./.checks/" + file + ".js");
  let html = renderToStaticMarkup(
    createElement(module[component], { s: view(db, r), p }),
  );
  if (!html.length) throw Error(component);
  console.log(component, r, p || "", html.length);
}
