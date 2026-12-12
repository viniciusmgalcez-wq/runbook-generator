import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type InventoryItem = {
  filename: string;
  type: string;
  details: Record<string, unknown>;
};

type GeneratedRunbook = {
  markdown: string;
  inventory: InventoryItem[];
  secrets_redacted: boolean;
};

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";
const DEMO_COMPOSE = `services:
  proxy:
    image: nginx:1.27
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - api
  api:
    build: .
    expose:
      - "8000"
    environment:
      DATABASE_URL: postgres://app:\${DB_PASSWORD}@db:5432/app
    depends_on:
      - db
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  db:
    image: postgres:16
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      POSTGRES_PASSWORD: \${DB_PASSWORD}
volumes:
  postgres_data:
`;

function MermaidDiagram({ source }: { source: string }) {
  const [svg, setSvg] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    const id = `diagram-${Math.random().toString(36).slice(2)}`;
    setSvg("");
    setFailed(false);
    void (async () => {
      try {
        const { default: mermaid } = await import("mermaid");
        if (!active) return;
        mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "neutral" });
        const { svg: rendered } = await mermaid.render(id, source);
        if (active) setSvg(rendered);
      } catch {
        if (active) setFailed(true);
      }
    })();
    return () => { active = false; };
  }, [source]);

  if (failed) return <pre className="diagram-fallback">{source}</pre>;
  return svg
    ? <div className="mermaid-output" dangerouslySetInnerHTML={{ __html: svg }} />
    : <div className="diagram-loading">Renderizando diagrama…</div>;
}

function App() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [result, setResult] = useState<GeneratedRunbook | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);

  const addFiles = (selected: FileList | File[]) => {
    const accepted = Array.from(selected).filter((file) => /\.(ya?ml|conf|nginx|sh|bash|rules|firewall|env|txt)$/i.test(file.name));
    setFiles((current) => [...current, ...accepted].slice(0, 5));
    setError("");
  };

  const generate = async () => {
    if (!files.length) {
      setError("Adicione ao menos um arquivo de configuração.");
      return;
    }
    setBusy(true);
    setError("");
    setResult(null);
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    try {
      const response = await fetch(`${API_BASE}/api/generate`, { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Não foi possível gerar o runbook.");
      setResult(payload as GeneratedRunbook);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha de comunicação com a API.");
    } finally {
      setBusy(false);
    }
  };

  const downloadMarkdown = () => {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([result.markdown], { type: "text/markdown;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "runbook.md";
    link.click();
    URL.revokeObjectURL(url);
  };

  const downloadZip = async () => {
    if (!result) return;
    try {
      const response = await fetch(`${API_BASE}/api/export/zip`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ markdown: result.markdown, inventory: result.inventory }),
      });
      if (!response.ok) throw new Error("Não foi possível criar o arquivo ZIP.");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "runbook-bundle.zip";
      link.click();
      URL.revokeObjectURL(url);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha ao exportar ZIP.");
    }
  };

  const useDemo = () => {
    setFiles([new File([DEMO_COMPOSE], "docker-compose.yml", { type: "text/yaml" })]);
    setError("");
  };

  const downloadDemo = () => {
    const url = URL.createObjectURL(new Blob([DEMO_COMPOSE], { type: "text/yaml;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "docker-compose-demo.yml";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Runbook Studio início">
          <span className="brand-mark">R</span>
          <span>runbook<span className="brand-light">.studio</span></span>
        </a>
        <span className="topbar-note"><span className="status-dot" /> GERADOR DE DOCUMENTAÇÃO TÉCNICA</span>
      </header>

      <section className="intro">
        <div className="eyebrow"><span>✳</span> DA CONFIGURAÇÃO À OPERAÇÃO</div>
        <h1>Seu sistema, <em>documentado.</em></h1>
        <p>Adicione configurações de infraestrutura. Receba um runbook operacional, diagrama e plano de recuperação.</p>
      </section>

      <section className="workspace">
        <aside className="source-panel">
          <div className="panel-heading">
            <div><span className="step-number">01</span><h2>Arquivos de origem</h2></div>
            <span className="file-count">{files.length}/5</span>
          </div>
          <button
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); addFiles(event.dataTransfer.files); }}
            type="button"
          >
            <span className="upload-icon">↑</span>
            <strong>Arraste arquivos aqui</strong>
            <span>ou <u>selecione do computador</u></span>
            <small>YML · CONF · SH · RULES · até 1 MB cada</small>
          </button>
          <input ref={inputRef} className="visually-hidden" type="file" multiple accept=".yml,.yaml,.conf,.nginx,.sh,.bash,.rules,.firewall,.env,.txt" onChange={(event) => event.target.files && addFiles(event.target.files)} />

          <div className="file-list">
            {files.map((file, index) => (
              <div className="file-row" key={`${file.name}-${index}`}>
                <span className="file-icon">{file.name.toLowerCase().endsWith(".sh") ? "$" : "{}"}</span>
                <span className="file-name">{file.name}<small>{(file.size / 1024).toFixed(1)} KB</small></span>
                <button aria-label={`Remover ${file.name}`} className="remove-file" onClick={() => setFiles((current) => current.filter((_, fileIndex) => fileIndex !== index))}>×</button>
              </div>
            ))}
          </div>

          <div className="privacy-note"><span>◇</span><p>Valores de segredos reconhecidos são ocultados antes do envio. Revise os arquivos e não envie credenciais reais.</p></div>
          <div className="demo-actions">
            <button className="demo-link" onClick={useDemo} type="button">↳ Carregar exemplo</button>
            <button className="demo-link" onClick={downloadDemo} type="button">↓ Baixar arquivo .yml</button>
          </div>
          {error && <div className="error-message" role="alert">{error}</div>}
          <button className="generate-button" disabled={busy || !files.length} onClick={generate}>
            {busy ? <><span className="spinner" /> Gerando documentação…</> : <>Gerar runbook <span>↗</span></>}
          </button>
        </aside>

        <section className="preview-panel">
          <div className="panel-heading preview-heading">
            <div><span className="step-number">02</span><h2>Documentação gerada</h2></div>
            {result && <div className="export-actions"><button onClick={downloadMarkdown}>↓ .MD</button><button onClick={downloadZip}>↓ .ZIP</button></div>}
          </div>
          {result ? (
            <div className="document-preview">
              {result.secrets_redacted && <div className="redaction-banner">Segredos reconhecidos foram removidos antes do envio à IA.</div>}
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  code({ className, children, ...props }) {
                    if (className?.includes("language-mermaid")) return <MermaidDiagram source={String(children).replace(/\n$/, "")} />;
                    return <code className={className} {...props}>{children}</code>;
                  },
                }}
              >{result.markdown}</ReactMarkdown>
            </div>
          ) : (
            <div className="empty-preview">
              <div className="preview-illustration">
                <div className="mini-card"><span>compose.yml</span><i /><i /><i /></div>
                <div className="transform-arrow">→</div>
                <div className="mini-doc"><b>≡</b><i /><i /><i /><i /><i /></div>
              </div>
              <strong>O runbook aparece aqui</strong>
              <p>Resumo, mapa de arquitetura, procedimentos de operação e checklist de DR — em um só lugar.</p>
              <div className="output-tags"><span>MARKDOWN</span><span>MERMAID</span><span>DR CHECKLIST</span></div>
            </div>
          )}
        </section>
      </section>
      <footer><span>RUNBOOK STUDIO <span className="footer-separator">/</span> LOCAL FIRST</span><span>Feito para quem mantém sistemas em produção.</span></footer>
    </main>
  );
}

export default App;
