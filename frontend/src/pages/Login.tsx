import { useState } from "react";
import { Navigate } from "react-router-dom";
import { Button, Card, Field, TextInput } from "../components/ui";
import { useAuth } from "../lib/auth";

const DEMOS = [
  ["Payment operations", "ops@fraudpulse.local", "demo-ops-pass"],
  ["Fraud analyst", "analyst@fraudpulse.local", "demo-analyst-pass"],
  ["ML engineer", "ml@fraudpulse.local", "demo-ml-pass"],
];

export function Login() {
  const { session, login } = useAuth();
  const [email, setEmail] = useState("ml@fraudpulse.local");
  const [password, setPassword] = useState("demo-ml-pass");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (session) return <Navigate to="/" replace />;
  return (
    <div className="grid min-h-screen place-items-center bg-navy px-4">
      <Card className="w-full max-w-md p-6">
        <p className="text-xs uppercase tracking-[0.16em] text-teal">FraudPulse AI</p>
        <h1 className="mt-2 font-serif text-3xl text-navy">Sign in to the demo</h1>
        <p className="mt-2 text-sm text-slate-600">Local accounts only. These passwords are not production secrets.</p>
        <form
          className="mt-5 space-y-3"
          onSubmit={async (event) => {
            event.preventDefault();
            setBusy(true);
            setError(null);
            try {
              await login(email, password);
            } catch (err) {
              setError(err instanceof Error ? err.message : "Sign-in failed");
            } finally {
              setBusy(false);
            }
          }}
        >
          <Field label="Email">
            <TextInput value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
          </Field>
          <Field label="Password">
            <TextInput type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
          </Field>
          {error && (
            <p role="alert" className="text-sm text-red-700">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? "Signing in…" : "Sign in"}
          </Button>
        </form>
        <ul className="mt-5 space-y-2 text-sm">
          {DEMOS.map(([label, demoEmail, demoPassword]) => (
            <li key={demoEmail}>
              <button
                type="button"
                className="text-left text-teal"
                onClick={() => {
                  setEmail(demoEmail);
                  setPassword(demoPassword);
                }}
              >
                {label}: {demoEmail}
              </button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
