export const config = {
  api: (
    import.meta.env.VITE_BUYER_API_URL ||
    (import.meta.env.DEV
      ? "/api"
      : "https://c92i8asi3a.execute-api.us-east-1.amazonaws.com")
  ).replace(/\/$/, ""),
  client: import.meta.env.VITE_COGNITO_CLIENT_ID || "geb355b9p04bpn3je207muk8r",
  region: import.meta.env.VITE_COGNITO_REGION || "us-east-1",
};

export interface Budget {
  teto_unidades: number;
  gasto_confirmado_unidades: number;
  reservado_unidades: number;
  disponivel_unidades: number;
}

export interface Task {
  tarefa_id: string;
  pedido: string;
  status: string;
  orcamento?: Budget;
  comprovantes_pagamento?: { transacao: string; valor_unidades: number }[];
  resultado?: {
    resposta?: string;
    consultas_confirmadas?: {
      servico: string;
      pedido: Record<string, string>;
      transacao?: string;
    }[];
    bloqueios_compra?: {
      servico: string;
      motivo: string;
      assinatura_solicitada: boolean;
      valor_solicitado_unidades?: number;
    }[];
  };
  aviso?: string;
}

export interface Session {
  token: string;
  expires: number;
  email: string;
  user: string;
}

export interface Chat {
  conversa_id: string;
  titulo: string;
  criada_em: string;
  atualizada_em: string;
  excluindo: boolean;
}

export interface Challenge {
  session: string;
  username: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status = 0,
    public taskId?: string,
  ) {
    super(message);
  }
}

// Tokens e senhas nunca são gravados em storage ou logs.
async function cognito(operation: string, body: object) {
  const response = await fetch(
    `https://cognito-idp.${config.region}.amazonaws.com/`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/x-amz-json-1.1",
        "X-Amz-Target": `AWSCognitoIdentityProviderService.${operation}`,
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(20000),
      cache: "no-store",
      credentials: "omit",
    },
  );
  const data = await response.json();
  if (!response.ok) {
    const code = String(data.__type || "")
      .split("#")
      .pop();
    const errors: Record<string, string> = {
      NotAuthorizedException:
        "E-mail ou senha incorretos, ou senha temporária expirada.",
      UserNotFoundException: "E-mail ou senha incorretos.",
      PasswordResetRequiredException:
        "Sua senha precisa ser redefinida. Solicite ajuda ao responsável pelo convite.",
      InvalidPasswordException:
        "Use ao menos 12 caracteres, com maiúscula, minúscula, número e símbolo.",
      TooManyRequestsException:
        "Muitas tentativas. Aguarde um pouco antes de tentar novamente.",
      CodeMismatchException: "Código incorreto. Confira o e-mail recebido.",
    };
    throw new ApiError(
      errors[code || ""] ||
        "Não foi possível entrar. Confira seu convite ou tente novamente mais tarde.",
      response.status,
    );
  }
  return data;
}

async function authResult(
  data: Record<string, any>,
  email: string,
): Promise<Session | Challenge> {
  if (data.ChallengeName === "NEW_PASSWORD_REQUIRED" && data.Session) {
    return {
      session: data.Session,
      username:
        data.ChallengeParameters?.USER_ID_FOR_SRP ||
        data.ChallengeParameters?.USERNAME ||
        email,
    };
  }
  if (!data.AuthenticationResult?.AccessToken) {
    throw new ApiError(
      "Seu acesso exige uma etapa adicional. Solicite ajuda ao responsável pelo convite.",
    );
  }
  const token = data.AuthenticationResult.AccessToken;
  // A identidade é conferida no backend; não usamos claims decodificadas como autorização.
  const identity = await request("/buyer/sessao", token);
  if (!identity.autenticado || typeof identity.usuario_id !== "string")
    throw new ApiError("Sessão não confirmada pelo servidor.");
  return {
    token,
    email,
    user: identity.usuario_id,
    expires:
      Date.now() + Number(data.AuthenticationResult.ExpiresIn || 3600) * 1000,
  };
}

export async function login(email: string, password: string) {
  return authResult(
    await cognito("InitiateAuth", {
      AuthFlow: "USER_PASSWORD_AUTH",
      ClientId: config.client,
      AuthParameters: { USERNAME: email, PASSWORD: password },
    }),
    email,
  );
}

export async function changePassword(
  challenge: Challenge,
  password: string,
  email: string,
) {
  return authResult(
    await cognito("RespondToAuthChallenge", {
      ClientId: config.client,
      ChallengeName: "NEW_PASSWORD_REQUIRED",
      Session: challenge.session,
      ChallengeResponses: {
        USERNAME: challenge.username,
        NEW_PASSWORD: password,
      },
    }),
    email,
  );
}

export async function signOut(token: string) {
  await cognito("GlobalSignOut", { AccessToken: token });
}

export async function request(
  path: string,
  token: string,
  body?: object,
  signal?: AbortSignal,
  method: "GET" | "POST" | "DELETE" = body ? "POST" : "GET",
): Promise<any> {
  const response = await fetch(`${config.api}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: signal
      ? AbortSignal.any([signal, AbortSignal.timeout(20000)])
      : AbortSignal.timeout(20000),
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
  });
  const data = await response.json();
  if (!response.ok) {
    throw new ApiError(
      response.status === 401 || response.status === 403
        ? "Sua sessão expirou. Entre novamente para acompanhar sua tarefa."
        : data.erro || "Não foi possível consultar o servidor.",
      response.status,
      data.tarefa_id,
    );
  }
  return data;
}

export const terminal = (status: string) =>
  ["concluida", "interrompida", "falhou", "revisao_necessaria"].includes(
    status,
  );
export const money = (units: number) =>
  (units / 1_000_000).toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 6,
  });
export const validTaskId = (value: string) =>
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
