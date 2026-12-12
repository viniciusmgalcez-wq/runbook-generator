# Arquitetura

## Visão geral

Aplicação local de geração de documentação. O navegador envia arquivos de texto à API; a API valida e sanitiza o conteúdo, extrai metadados heurísticos e encaminha a configuração sanitizada ao modelo selecionado no OpenRouter. O padrão atual é `nvidia/nemotron-3.5-lightning:free`; o raciocínio interno está desativado, a saída limitada a 1.400 tokens e o prompt pede um runbook conciso. A API devolve o Markdown e o inventário; o navegador renderiza Markdown/Mermaid e pode solicitar um ZIP.

```mermaid
flowchart LR
    U[Usuário] -->|YAML, conf, shell, firewall| W[React / Vite]
    W -->|POST multipart /api/generate| A[FastAPI]
    A --> V[Limites do corpo, formato e uploads]
    V --> R[Redação heurística de segredos]
    R --> P[Parsers de Compose, Nginx, shell e firewall]
    R --> S[Semáforo local de geração]
    S -->|Texto sanitizado| O[OpenRouter / modelo configurado]
    P -->|Inventário extraído| A
    O -->|Runbook Markdown + Mermaid| A
    A -->|Markdown, inventário, alerta de redação| W
    W -->|ReactMarkdown + renderização Mermaid| PRE[Preview]
    W -->|POST /api/export/zip| A
    A -->|runbook.md, diagram.mmd, inventory.json| Z[ZIP]
```

## Componentes e responsabilidades

| Componente | Responsabilidade |
| --- | --- |
| `web/src/App.tsx` | Seleção/arraste de arquivos, chamada da API, preview e downloads |
| `app/main.py` | Rotas FastAPI, validação de uploads, redação inicial e composição da resposta |
| `app/parsers/detect.py` | Detecção heurística por nome/conteúdo e extração do inventário |
| `app/llm/openrouter.py` | Prompt estruturado em português e chamada OpenRouter; não expõe a chave à interface |
| `app/export/archive.py` | ZIP sem configurações originais: Markdown, Mermaid extraído e inventário JSON |
| `samples/` | Configurações fictícias para testes e demonstração |

## Fluxo de geração

1. A interface aceita até cinco arquivos com extensões documentadas; a API limita o tamanho do corpo HTTP, valida extensão, UTF-8, limite individual e limite agregado de bytes.
2. A API tenta ocultar atribuições reconhecidas como segredo. O parser analisa o texto sanitizado e constrói metadados; o arquivo nunca é executado nem persistido.
3. O texto sanitizado é enviado ao OpenRouter. O prompt pede as seções Resumo, Diagrama, Inventário, Operação, Incidentes comuns e DR checklist, e orienta o modelo a distinguir fatos de suposições.
4. A interface recebe Markdown e inventário. Blocos Mermaid são renderizados sob demanda; exportar ZIP inclui apenas os artefatos gerados, não os arquivos de entrada.

## API local

| Método e rota | Entrada | Saída |
| --- | --- | --- |
| `GET /api/health` | — | Estado básico da API |
| `POST /api/generate` | Multipart com campo `files` repetido | `markdown`, `inventory`, `secrets_redacted` |
| `POST /api/export/zip` | JSON com `markdown` e `inventory` | Arquivo `runbook-bundle.zip` |

O frontend usa `http://127.0.0.1:8000` por padrão. `VITE_API_BASE` permite configurar outra URL no build do frontend. A lista CORS aceita as origens de desenvolvimento em `localhost:5173` e `127.0.0.1:5173`.

## Decisões e limites arquiteturais

- API sem banco de dados ou persistência intencional de uploads/resultados; o tratamento multipart pode usar spool temporário gerenciado pela stack ASGI.
- Integração direta com OpenRouter via HTTPX; modelo, chave e metadados de aplicação são configurados pelo ambiente.
- O modelo gratuito padrão depende de disponibilidade e limites do OpenRouter/provedor; a aplicação não faz fallback automático para outro modelo. Limites temporários do provedor retornam `503` e `Retry-After` quando disponível.
- Gerações são limitadas por um semáforo em memória por processo; requisições acima da capacidade recebem `503` com `Retry-After`. Isso não é rate limiting distribuído e não substitui um proxy/limiter de borda em produção.
- Extração é baseada em padrões, não em parsers completos de cada dialeto. O inventário ajuda a contextualizar a geração, mas não é uma validação da configuração.
- O Markdown do modelo não passa por validação estrutural; a qualidade e completude devem ser revisadas antes de uso operacional.
- A aplicação é um protótipo local. CORS não é autenticação e não deve ser interpretado como controle de acesso.
