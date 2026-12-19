export async function api(data: any) {
  const response = await fetch("/api", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: sessionStorage.fg || "",
    },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (result.error) throw Error(result.error);
  if (result.key) sessionStorage.fg = result.key;
  return result;
}
