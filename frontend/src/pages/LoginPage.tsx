import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { request, type ApiError } from "../api";
import drawing from "../assets/logo/pigbot-horizontal.svg?raw";
import { PigbotWindow } from "../pigbot/PigbotWindow";
import { usePhone } from "../ui/phone";

const WRONG = "Usuário ou senha não conferem. Tente de novo.";
const OFFLINE = "Sem conexão com o servidor. Confira a internet e tente de novo.";

/** A lost connection must not look like a wrong password. */
function textOf({ status, message }: ApiError): string {
  return status === 401 ? WRONG : status === 0 ? OFFLINE : message;
}

export function LoginPage() {
  const client = useQueryClient();
  // On a phone, the keyboard would cover half of the page.
  const phone = usePhone();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState<{ text: string; fields: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  async function login(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (!username.trim() || !password) {
      setError({ text: "Escreva o usuário e a senha.", fields: true });
      return;
    }
    setBusy(true);
    try {
      await request("POST", "login", { username: username.trim(), password });
      await client.resetQueries();
    } catch (failure) {
      const problem = failure as ApiError;
      setError({ text: textOf(problem), fields: problem.status === 401 });
      setBusy(false);
    }
  }

  const field = {
    className: error?.fields ? "invalid" : undefined,
    "aria-invalid": error?.fields || undefined,
    "aria-describedby": error ? "login-error" : undefined,
  };
  return (
    <main className="login">
      <div className="login-pig">
        <PigbotWindow mood={error ? "sad" : "calm"} />
        <p>O porquinho que cuida do dinheiro da casa.</p>
      </div>
      <form className="form login-form" noValidate onSubmit={login}>
        <span
          className="logo"
          role="img"
          aria-label="Pigbot"
          dangerouslySetInnerHTML={{ __html: drawing }}
        />
        <h1>Entrar</h1>
        <div className="field">
          <label htmlFor="username">Usuário</label>
          <input
            {...field}
            id="username"
            autoFocus={!phone}
            autoComplete="username"
            autoCapitalize="none"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="password">Senha</label>
          <span className="with-button">
            <input
              {...field}
              id="password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button
              type="button"
              className="text-button"
              aria-label={visible ? "Esconder a senha" : "Mostrar a senha"}
              onClick={() => setVisible(!visible)}
            >
              {visible ? "Esconder" : "Mostrar"}
            </button>
          </span>
        </div>
        {error && (
          <p id="login-error" className="field-error" role="alert">
            {error.text}
          </p>
        )}
        <button className="action-button save" disabled={busy}>
          Entrar
        </button>
      </form>
    </main>
  );
}
