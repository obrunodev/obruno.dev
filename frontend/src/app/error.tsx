"use client";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="wrap" style={{ padding: "96px 24px" }}>
      <p className="mono" style={{ fontSize: 12, color: "var(--fg-3)", marginBottom: 12 }}>
        obruno.dev
      </p>
      <h1 className="sec-title" style={{ marginBottom: 12 }}>
        Algo saiu do esperado.
      </h1>
      <p style={{ color: "var(--fg-3)", marginBottom: 24, maxWidth: 460 }}>
        Tente recarregar a página ou entre em contato diretamente pelo e-mail brunorpdev@gmail.com.
      </p>
      <button type="button" className="btn btn-p" onClick={() => reset()}>
        Tentar novamente
      </button>
    </main>
  );
}
