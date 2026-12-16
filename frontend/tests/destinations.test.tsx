import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Destinations from "../src/components/Destinations";

class TestPointerEvent extends MouseEvent {
  readonly pointerId: number;
  readonly pointerType: string;
  constructor(type: string, init: PointerEventInit = {}) {
    super(type, init);
    this.pointerId = init.pointerId ?? 1;
    this.pointerType = init.pointerType ?? "mouse";
  }
}

beforeEach(() => {
  vi.stubGlobal("PointerEvent", TestPointerEvent);
  Object.defineProperty(window, "innerWidth", {
    configurable: true,
    value: 1280,
  });
});
afterEach(() => vi.unstubAllGlobals());

function mount() {
  const onChoose = vi.fn();
  render(<Destinations frozen={false} onChoose={onChoose} />);
  const carousel = screen.getByRole("region", {
    name: "Carrossel de destinos",
  });
  Object.defineProperty(carousel, "clientWidth", {
    configurable: true,
    value: 600,
  });
  Object.defineProperty(carousel, "scrollWidth", {
    configurable: true,
    value: 2400,
  });
  for (let i = 0; i < carousel.children.length; i++)
    Object.defineProperty(carousel.children[i], "offsetLeft", {
      configurable: true,
      value: i * 300,
    });
  carousel.setPointerCapture = vi.fn();
  carousel.hasPointerCapture = vi.fn(() => true);
  carousel.releasePointerCapture = vi.fn();
  const scroll = vi.spyOn(carousel, "scrollTo");
  scroll.mockClear();
  return { carousel, scroll, onChoose };
}

describe("Arrasto e navegação dos destinos", () => {
  it("arrasta com mouse, muda de página e não consulta destino no clique do arrasto", () => {
    const { carousel, scroll, onChoose } = mount();
    fireEvent.pointerDown(carousel, {
      pointerId: 1,
      pointerType: "mouse",
      button: 0,
      clientX: 500,
      clientY: 20,
    });
    fireEvent.pointerMove(carousel, {
      pointerId: 1,
      pointerType: "mouse",
      clientX: 300,
      clientY: 20,
    });
    expect(carousel.scrollLeft).toBe(200);
    expect(carousel.setPointerCapture).toHaveBeenCalledWith(1);
    fireEvent.pointerUp(carousel, {
      pointerId: 1,
      pointerType: "mouse",
      clientX: 300,
    });
    expect(scroll).toHaveBeenCalledWith({ left: 600, behavior: "smooth" });
    expect(
      screen.getByRole("button", { name: "Página 2 de destinos" }),
    ).toHaveAttribute("aria-current", "true");
    fireEvent.click(
      screen.getAllByRole("button", { name: "Consultar no catálogo" })[0],
      { detail: 1 },
    );
    expect(onChoose).not.toHaveBeenCalled();
    expect(carousel).not.toHaveAttribute("data-dragging");
  });

  it("um clique sem arrasto continua consultando o destino", () => {
    const { carousel, onChoose } = mount();
    const button = screen.getAllByRole("button", {
      name: "Consultar no catálogo",
    })[0];
    fireEvent.pointerDown(button, {
      pointerId: 1,
      button: 0,
      clientX: 10,
      clientY: 10,
    });
    fireEvent.pointerUp(button, {
      pointerId: 1,
      button: 0,
      clientX: 10,
      clientY: 10,
    });
    fireEvent.click(button, { detail: 1 });
    expect(onChoose).toHaveBeenCalledTimes(1);
    expect(carousel.setPointerCapture).not.toHaveBeenCalled();
  });

  it("deixa toque nativo livre e sincroniza o indicador ao rolar", () => {
    const { carousel } = mount();
    fireEvent.pointerDown(carousel, {
      pointerId: 1,
      pointerType: "touch",
      clientX: 500,
    });
    fireEvent.pointerMove(carousel, {
      pointerId: 1,
      pointerType: "touch",
      clientX: 100,
    });
    expect(carousel.setPointerCapture).not.toHaveBeenCalled();
    expect(carousel.scrollLeft).toBe(0);
    carousel.scrollLeft = 1200;
    fireEvent.scroll(carousel);
    expect(
      screen.getByRole("button", { name: "Página 3 de destinos" }),
    ).toHaveAttribute("aria-current", "true");
  });

  it("mantém indicadores e teclado e volta à primeira página ao filtrar", () => {
    const { carousel, scroll } = mount();
    expect(
      screen.getAllByRole("button", { name: /Página .* de destinos/ }),
    ).toHaveLength(5);
    fireEvent.keyDown(carousel, { key: "ArrowRight" });
    expect(scroll).toHaveBeenLastCalledWith({ left: 600, behavior: "smooth" });
    fireEvent.click(
      screen.getByRole("button", { name: "Página 4 de destinos" }),
    );
    expect(scroll).toHaveBeenLastCalledWith({ left: 1800, behavior: "smooth" });
    fireEvent.click(screen.getByRole("button", { name: "Natureza" }));
    expect(
      screen.getByRole("button", { name: "Página 1 de destinos" }),
    ).toHaveAttribute("aria-current", "true");
  });

  it("cancelar o gesto limpa o arrasto e preserva rolagem vertical", () => {
    const { carousel } = mount();
    fireEvent.pointerDown(carousel, {
      pointerId: 1,
      button: 0,
      clientX: 200,
      clientY: 20,
    });
    fireEvent.pointerMove(carousel, {
      pointerId: 1,
      clientX: 190,
      clientY: 100,
    });
    expect(carousel.setPointerCapture).not.toHaveBeenCalled();
    fireEvent.pointerMove(carousel, { pointerId: 1, clientX: 20, clientY: 20 });
    expect(carousel).toHaveAttribute("data-dragging", "true");
    fireEvent.pointerCancel(carousel, { pointerId: 1 });
    expect(carousel).not.toHaveAttribute("data-dragging");
  });

  it("ajusta a paginação à largura do celular", () => {
    mount();
    Object.defineProperty(window, "innerWidth", {
      configurable: true,
      value: 390,
    });
    fireEvent.resize(window);
    expect(
      screen.getAllByRole("button", { name: /Página .* de destinos/ }),
    ).toHaveLength(9);
  });
});
