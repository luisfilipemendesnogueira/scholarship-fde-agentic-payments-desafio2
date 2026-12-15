import { useEffect, useRef, useState, type PointerEvent } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { places } from "../data/catalog";
import photos from "../data/photos.json";

export default function Destinations({
  frozen,
  onChoose,
}: {
  frozen: boolean;
  onChoose: (name: string, city: string) => void;
}) {
  const carousel = useRef<HTMLDivElement>(null);
  const drag = useRef<{
    id: number;
    x: number;
    y: number;
    left: number;
    page: number;
    moved: boolean;
  } | null>(null);
  const suppressClick = useRef(false);
  const [filter, setFilter] = useState("Todos");
  const [page, setPage] = useState(0);
  const [perPage, setPerPage] = useState(window.innerWidth <= 700 ? 1 : 2);
  useEffect(() => {
    const resize = () => setPerPage(window.innerWidth <= 700 ? 1 : 2);
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, []);
  const shown = places.filter(
    (place) => filter === "Todos" || place.category === filter,
  );
  const pages = Math.ceil(shown.length / perPage);
  const positions = (node: HTMLDivElement) => {
    const cards = Array.from(node.children) as HTMLElement[];
    const origin = cards[0]?.offsetLeft || 0;
    const limit = Math.max(0, node.scrollWidth - node.clientWidth);
    return Array.from({ length: pages }, (_, index) =>
      Math.min(
        limit,
        Math.max(0, (cards[index * perPage]?.offsetLeft || 0) - origin),
      ),
    );
  };
  const nearestPage = (node: HTMLDivElement) => {
    const offsets = positions(node);
    return offsets.reduce(
      (best, left, index) =>
        Math.abs(left - node.scrollLeft) <
        Math.abs(offsets[best] - node.scrollLeft)
          ? index
          : best,
      0,
    );
  };
  const move = (next: number) => {
    const node = carousel.current;
    if (!node) return;
    const index = Math.max(0, Math.min(pages - 1, next));
    node.scrollTo({
      left: positions(node)[index],
      behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
    setPage(index);
  };
  const startDrag = (event: PointerEvent<HTMLDivElement>) => {
    suppressClick.current = false;
    // Touch usa a rolagem nativa, preservando o gesto vertical e a inércia.
    if (event.pointerType === "touch" || event.button !== 0 || pages < 2)
      return;
    drag.current = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      left: event.currentTarget.scrollLeft,
      page,
      moved: false,
    };
  };
  const dragMove = (event: PointerEvent<HTMLDivElement>) => {
    const current = drag.current;
    if (!current || current.id !== event.pointerId) return;
    const dx = event.clientX - current.x;
    if (!current.moved) {
      if (
        Math.abs(dx) < 8 ||
        Math.abs(dx) <= Math.abs(event.clientY - current.y)
      )
        return;
      current.moved = true;
      event.currentTarget.dataset.dragging = "true";
      event.currentTarget.setPointerCapture?.(event.pointerId);
    }
    event.preventDefault();
    event.currentTarget.scrollLeft = Math.max(
      0,
      Math.min(
        event.currentTarget.scrollWidth - event.currentTarget.clientWidth,
        current.left - dx,
      ),
    );
  };
  const endDrag = (event: PointerEvent<HTMLDivElement>, cancelled = false) => {
    const current = drag.current;
    if (!current || current.id !== event.pointerId) return;
    drag.current = null;
    delete event.currentTarget.dataset.dragging;
    if (event.currentTarget.hasPointerCapture?.(event.pointerId))
      event.currentTarget.releasePointerCapture(event.pointerId);
    if (!current.moved) return;
    suppressClick.current = true;
    let next = nearestPage(event.currentTarget);
    const distance = current.x - event.clientX;
    if (!cancelled && next === current.page && Math.abs(distance) >= 40)
      next += Math.sign(distance);
    move(next);
  };
  useEffect(() => {
    setPage(0);
    carousel.current?.scrollTo({ left: 0, behavior: "instant" });
  }, [perPage, filter]);
  return (
    <section id="destinos" className="container secao-locais">
      <h2 className="titulo-secao">Destinos no Vale do Aço</h2>
      <div className="category-filter" aria-label="Filtrar destinos">
        {["Todos", "Natureza", "Cultura", "Lazer"].map((item) => (
          <button
            key={item}
            aria-pressed={filter === item}
            onClick={() => {
              setFilter(item);
              setPage(0);
              carousel.current?.scrollTo({ left: 0 });
            }}
          >
            {item}
          </button>
        ))}
      </div>
      <div className="carousel-line">
        <div className="carousel-wrapper">
          <button
            className="carousel-prev"
            aria-label="Destinos anteriores"
            onClick={() => move(page - 1)}
            disabled={page === 0}
          >
            <ChevronLeft size={24} />
          </button>
          <div
            className="carousel-container place-carousel"
            role="region"
            aria-label="Carrossel de destinos"
            tabIndex={0}
            ref={carousel}
            onPointerDown={startDrag}
            onPointerMove={dragMove}
            onPointerUp={endDrag}
            onPointerCancel={(event) => endDrag(event, true)}
            onLostPointerCapture={(event) => endDrag(event, true)}
            onPointerLeave={(event) => {
              if (drag.current && !drag.current.moved) endDrag(event, true);
            }}
            onDragStart={(event) => event.preventDefault()}
            onClickCapture={(event) => {
              if (suppressClick.current && event.detail > 0) {
                suppressClick.current = false;
                event.preventDefault();
                event.stopPropagation();
              }
            }}
            onKeyDown={(event) => {
              if (event.target !== event.currentTarget) return;
              if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
                event.preventDefault();
                move(page + (event.key === "ArrowRight" ? 1 : -1));
              }
            }}
            onScroll={(event) => {
              const node = event.currentTarget;
              setPage(nearestPage(node));
            }}
          >
            {shown.map((place) => {
              const photo = photos[place.image as keyof typeof photos];
              return (
                <article
                  className="cartao cartao-local place-card"
                  key={place.name}
                >
                  {photo ? (
                    <img
                      className="cartao-local__imagem"
                      src={photo.file}
                      alt={place.name}
                      loading="lazy"
                      draggable={false}
                    />
                  ) : (
                    <div className="cartao-local__imagem foto-indisponivel">
                      {place.name}
                    </div>
                  )}
                  <div className="cartao-local__conteudo">
                    <h3 className="cartao-local__titulo">{place.name}</h3>
                    <span className="cartao-local__localizacao">
                      {place.city}
                    </span>
                    <span className="cartao-local__categoria">
                      {place.category}
                    </span>
                    <button
                      className="place-action"
                      disabled={frozen}
                      onClick={() => onChoose(place.name, place.city)}
                    >
                      Consultar no catálogo
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
          <button
            className="carousel-next"
            aria-label="Próximos destinos"
            onClick={() => move(page + 1)}
            disabled={page === pages - 1}
          >
            <ChevronRight size={24} />
          </button>
        </div>
        <div className="carousel-indicators">
          {Array.from({ length: pages }, (_, index) => (
            <button
              key={index}
              aria-label={`Página ${index + 1} de destinos`}
              aria-current={index === page ? "true" : undefined}
              className={`carousel-indicator ${index === page ? "carousel-indicator-active" : ""}`}
              onClick={() => move(index)}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
