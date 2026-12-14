import { terminal, type Task } from "../services/api";

export interface Turn {
  key: string;
  question: string;
  task?: Task;
  sending?: boolean;
  error?: string;
}

export function conversationRequest(turns: Turn[], question: string) {
  const history = turns
    .filter(
      (turn) =>
        turn.task?.status === "concluida" && turn.task.resultado?.resposta,
    )
    .slice(-4)
    .map(
      (turn) =>
        `Viajante: ${turn.question.slice(0, 1200)}\nAgente: ${turn.task!.resultado!.resposta!.slice(0, 2000)}`,
    )
    .join("\n\n");
  const prefix =
    "Histórico da conversa para referência. Revalide informações que dependem de disponibilidade, data ou horário. Cada pedido tem seu próprio teto definido pela aplicação.\n\n";
  const suffix = "\n\nPedido atual do viajante:\n";
  const room = 8000 - prefix.length - suffix.length - question.length;
  if (!history || room < 300) return question;
  return prefix + history.slice(-room) + suffix + question;
}

export function conversationTotals(turns: Turn[]) {
  const seen = new Set<string>();
  let spent = 0;
  let reserved = 0;
  for (const turn of turns) {
    if (!turn.task?.orcamento || seen.has(turn.task.tarefa_id)) continue;
    seen.add(turn.task.tarefa_id);
    spent += turn.task.orcamento.gasto_confirmado_unidades;
    reserved += turn.task.orcamento.reservado_unidades;
  }
  return { spent, reserved };
}

export function hasUnfinished(turns: Turn[]) {
  return turns.some(
    (turn) => turn.sending || (turn.task && !terminal(turn.task.status)),
  );
}
