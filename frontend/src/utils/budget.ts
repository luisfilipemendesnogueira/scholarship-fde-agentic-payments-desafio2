// O backend recebe ponto decimal. Unidades precisam manter precisão inteira no JSON.
export function parseCap(
  value: string,
): { value: string; units: number } | null {
  const normalized = value.trim().replace(",", ".");
  if (!/^[0-9]+(?:\.[0-9]{1,6})?$/.test(normalized)) return null;
  const [integer, fraction = ""] = normalized.split(".");
  const units = Number(integer) * 1_000_000 + Number(fraction.padEnd(6, "0"));
  if (!Number.isSafeInteger(units)) return null;
  return { value: normalized, units };
}
