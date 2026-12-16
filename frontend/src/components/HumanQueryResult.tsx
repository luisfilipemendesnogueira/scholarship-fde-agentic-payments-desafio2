import { ExternalLink } from "lucide-react";
import {
  money,
  SERVICES,
  type Result,
  type Service,
} from "../services/humanPayment";

export type DisplayedQuery = Result & { service: Service };
type Session = {
  atracao_id: string;
  atividade: string;
  horario: string;
  duracao_minutos: number;
  price: string;
  vagas?: number;
};
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const integer = (value: unknown): value is number =>
  typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const validDay = (value: unknown): value is string =>
  typeof value === "string" &&
  /^\d{4}-\d{2}-\d{2}$/.test(value) &&
  Number.isFinite(Date.parse(value)) &&
  new Date(value).toISOString().slice(0, 10) === value;
export const readableDay = (day: string) => day.split("-").reverse().join("/");
const hour = (value: string) => {
  const [h, m] = value.split(":");
  return `${Number(h)}h${m === "00" ? "" : m}`;
};
const duration = (minutes: number) =>
  minutes < 60
    ? `${minutes} min`
    : `${Math.floor(minutes / 60)}h${minutes % 60 ? String(minutes % 60).padStart(2, "0") : ""}`;
const brl = (value: string) =>
  new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(Number(value));
const activity = (name: string) =>
  name.replace(/ — demonstração fictícia$/, "");
const locationName = (id: string, names: Record<string, string>) =>
  names[id] ?? id.replaceAll("-", " ").replace(/^./, (c) => c.toUpperCase());
const invalid = (
  <p>
    Não foi possível organizar os dados recebidos. Você pode conferi-los em “Ver
    dados técnicos”, abaixo.
  </p>
);

function sessions(
  data: Record<string, unknown>,
  service: Service,
): Session[] | null {
  if (!Array.isArray(data.sessoes)) return null;
  const result: Session[] = [];
  for (const row of data.sessoes) {
    if (!record(row)) return null;
    const price =
      row[service === "agenda" ? "preco_referencia_brl" : "preco_final_brl"];
    if (
      typeof row.atracao_id !== "string" ||
      typeof row.atividade !== "string" ||
      typeof row.horario !== "string" ||
      !/^([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/.test(row.horario) ||
      !integer(row.duracao_minutos) ||
      typeof price !== "string" ||
      !/^\d+(?:\.\d{1,2})?$/.test(price) ||
      !Number.isFinite(Number(price)) ||
      (service === "bilheteria" && !integer(row.vagas_disponiveis))
    )
      return null;
    result.push({
      atracao_id: row.atracao_id,
      atividade: row.atividade,
      horario: row.horario,
      duracao_minutos: row.duracao_minutos,
      price,
      ...(service === "bilheteria"
        ? { vagas: row.vagas_disponiveis as number }
        : {}),
    });
  }
  return result;
}

function SessionResult({
  data,
  service,
  names,
}: {
  data: Record<string, unknown>;
  service: Service;
  names: Record<string, string>;
}) {
  const rows = sessions(data, service);
  const title = service === "agenda" ? "Agenda" : "Vagas e preços finais";
  if (!validDay(data.data) || rows === null)
    return (
      <>
        <h2>{title}</h2>
        {invalid}
      </>
    );
  const groups = new Map<string, Map<string, Session[]>>();
  for (const row of rows) {
    if (!groups.has(row.atracao_id)) groups.set(row.atracao_id, new Map());
    const local = groups.get(row.atracao_id)!;
    const key = JSON.stringify([row.atividade, row.duracao_minutos, row.price]);
    if (!local.has(key)) local.set(key, []);
    local.get(key)!.push(row);
  }
  return (
    <>
      <h2>
        {title} de {readableDay(data.data)}
      </h2>
      {rows.length === 0 ? (
        <p>
          Não há programação cadastrada para esta data. Isso não significa que
          os locais estejam fechados.
        </p>
      ) : (
        [...groups].map(([id, events]) => (
          <section
            className="human-venue"
            key={id}
            aria-label={locationName(id, names)}
          >
            <h3>{locationName(id, names)}</h3>
            {[...events].map(([key, entries]) => {
              const first = entries[0]!;
              return (
                <article className="human-activity" key={key}>
                  <h4>{activity(first.atividade)}</h4>
                  <p className="human-result-meta">
                    Duração: {duration(first.duracao_minutos)}
                  </p>
                  <p className="human-ticket-price">
                    <strong>
                      {Number(first.price) === 0
                        ? "Gratuito"
                        : brl(first.price)}
                    </strong>
                    {Number(first.price) !== 0 && " por pessoa"}
                  </p>
                  {service === "agenda" ? (
                    <p>
                      Horários:{" "}
                      <strong>
                        {[...entries]
                          .sort((a, b) => a.horario.localeCompare(b.horario))
                          .map((r) => hour(r.horario))
                          .join(" e ")}
                      </strong>
                    </p>
                  ) : (
                    <ul className="human-session-slots">
                      {[...entries]
                        .sort((a, b) => a.horario.localeCompare(b.horario))
                        .map((r, index) => (
                          <li key={`${r.horario}:${index}`}>
                            <strong>{hour(r.horario)}</strong>
                            <span
                              className={r.vagas === 0 ? "human-sold-out" : ""}
                            >
                              {r.vagas === 0
                                ? "Esgotada"
                                : `${r.vagas} vagas informadas`}
                            </span>
                          </li>
                        ))}
                    </ul>
                  )}
                </article>
              );
            })}
          </section>
        ))
      )}
      <p className="human-result-note">
        {service === "agenda"
          ? "Preços de referência; vagas e preço final não foram confirmados."
          : "Preços finais e vagas informados nesta consulta; não há reserva de ingressos."}{" "}
        Informações simuladas.
      </p>
    </>
  );
}

function TripResult({
  data,
  names,
}: {
  data: Record<string, unknown>;
  names: Record<string, string>;
}) {
  const modes: Record<string, string> = {
    carro: "de carro",
    onibus: "de ônibus",
    bicicleta: "de bicicleta",
    a_pe: "a pé",
  };
  const instant = (value: unknown) =>
    typeof value === "string" &&
    /(?:Z|[+-]\d{2}:\d{2})$/.test(value) &&
    Number.isFinite(Date.parse(value));
  if (
    typeof data.origem !== "string" ||
    typeof data.destino !== "string" ||
    typeof data.meio !== "string" ||
    !Object.hasOwn(modes, data.meio) ||
    !integer(data.duracao_minutos) ||
    !instant(data.saida) ||
    !instant(data.chegada_estimada)
  )
    return (
      <>
        <h2>Resultado do trajeto</h2>
        {invalid}
      </>
    );
  const format = (value: string) =>
    new Intl.DateTimeFormat("pt-BR", {
      timeZone: "America/Sao_Paulo",
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    }).format(new Date(value));
  return (
    <>
      <h2>Trajeto {modes[data.meio]}</h2>
      <p className="human-route">
        {locationName(data.origem, names)} <span aria-label="até">→</span>{" "}
        {locationName(data.destino, names)}
      </p>
      <p className="human-duration">
        <strong>{duration(data.duracao_minutos)}</strong>
        <span> de duração estimada</span>
      </p>
      <dl className="human-trip-times">
        <div>
          <dt>Saída</dt>
          <dd>{format(data.saida as string)}</dd>
        </div>
        <div>
          <dt>Chegada estimada</dt>
          <dd>{format(data.chegada_estimada as string)}</dd>
        </div>
      </dl>
      <p className="human-result-note">
        Horários de Brasília. Estimativa simulada.
      </p>
    </>
  );
}

export default function HumanQueryResult({
  result,
  names,
}: {
  result: DisplayedQuery;
  names: Record<string, string>;
}) {
  return (
    <section
      className="human-card human-result"
      aria-label="Consulta mais recente"
    >
      <div className="human-result-label">
        <span>Consulta mais recente</span>
        <strong>Consulta confirmada</strong>
      </div>
      {record(result.data) ? (
        result.service === "mobilidade" ? (
          <TripResult data={result.data} names={names} />
        ) : (
          <SessionResult
            data={result.data}
            service={result.service}
            names={names}
          />
        )
      ) : (
        <>
          <h2>{SERVICES[result.service].name}</h2>
          {invalid}
        </>
      )}
      <details className="human-disclosure">
        <summary>Pagamento e comprovante</summary>
        <div className="human-disclosure-body">
          <p>
            Valor pago: <strong>{money(result.amount)} USDC de teste</strong>
          </p>
          <a
            className="human-back"
            href={`https://base-sepolia.blockscout.com/tx/${result.transaction}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            Ver comprovante <ExternalLink size={16} />
          </a>
          <code className="human-address">{result.transaction}</code>
        </div>
      </details>
      <details className="human-disclosure">
        <summary>Ver dados técnicos</summary>
        <pre>{JSON.stringify(result.data, null, 2)}</pre>
      </details>
    </section>
  );
}
