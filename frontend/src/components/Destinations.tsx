import { useEffect, useRef, useState } from "react";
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
  const [filter, setFilter] = useState("Todos");
  const [page, setPage] = useState(0);
  const [perPage, setPerPage] = useState(
    window.innerWidth < 800 ? 1 : window.innerWidth < 1080 ? 2 : 3,
  );
  useEffect(() => {
    const resize = () =>
      setPerPage(
        window.innerWidth < 800 ? 1 : window.innerWidth < 1080 ? 2 : 3,
      );
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, []);
  const shown = places.filter(
    (place) => filter === "Todos" || place.category === filter,
  );
  const pages = Math.ceil(shown.length / perPage);
  const move = (next: number) => {
    const node = carousel.current;
    if (!node) return;
    const index = Math.max(0, Math.min(pages - 1, next));
    node.scrollTo({
      left: index * (node.clientWidth + 48),
      behavior: "smooth",
    });
    setPage(index);
  };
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
            ref={carousel}
            onScroll={(event) => {
              const node = event.currentTarget;
              const width = node.clientWidth + 48;
              setPage(Math.min(pages - 1, Math.round(node.scrollLeft / width)));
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
