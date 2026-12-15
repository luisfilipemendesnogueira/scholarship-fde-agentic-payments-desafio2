// O backend recebe somente ponto decimal e continua validando o limite por tarefa.
export function parseCap(
  value: string,
): { value: string; units: number } | null {
  const normalized = value.trim().replace(",", ".");
  if (!/^\d{1,6}(?:\.\d{1,6})?$/.test(normalized)) return null;
  const [integer, fraction = ""] = normalized.split(".");
  const units = Number(integer) * 1_000_000 + Number(fraction.padEnd(6, "0"));
  if (units > 50_000) return null;
  return { value: normalized, units };
}
