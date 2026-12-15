import { describe, expect, it } from "vitest";
import { parseCap } from "../src/utils/budget";

describe("Teto digitado por pedido", () => {
  it.each([
    ["0", "0", 0],
    ["0,05", "0.05", 50000],
    ["0.05", "0.05", 50000],
    ["0,025001", "0.025001", 25001],
    ["0.000001", "0.000001", 1],
    [" 0,03 ", "0.03", 30000],
  ])("converte %s sem arredondar unidades", (input, value, units) => {
    expect(parseCap(input)).toEqual({ value, units });
  });
  it.each([
    "",
    " ",
    "0,",
    "-1",
    "0.050001",
    "1",
    "NaN",
    "Infinity",
    "1e-2",
    "0.0000001",
    "0,01.2",
  ])("recusa valor inválido %s", (input) => expect(parseCap(input)).toBeNull());
});
