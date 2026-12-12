# Runbook Generator

Aplicação local que recebe arquivos Compose, Nginx, deploy e firewall, extrai inventário e gera um runbook em português com um modelo gratuito do OpenRouter. A interface React mostra Markdown e Mermaid e exporta `.md` ou um ZIP com runbook, diagrama e inventário.

## Requisitos

- Python 3.11+
- Node.js 20+
- Uma chave de API do [OpenRouter](https://openrouter.ai/)

## Executar localmente

No diretório do projeto:

```bash
cp .env.example .env
# Edite .env e informe OPENROUTER_API_KEY
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Em outro terminal:

```bash
cd web
npm install
npm run dev
```

Abra <http://localhost:5173>. A API fica em <http://127.0.0.1:8000>; healthcheck em `/api/health`.
O padrão é `nvidia/nemotron-3.5-lightning:free`, escolhido para priorizar respostas mais rápidas. A chamada desativa tokens de raciocínio que não aparecem no documento e limita a saída a 1.400 tokens. A chave OpenRouter ainda é necessária; disponibilidade, filas e limites do modelo gratuito dependem do provedor. Para selecionar outro modelo, altere `OPENROUTER_MODEL` no `.env`.

## Limites de resiliência

Os padrões limitam cada arquivo a 1 MiB, o total dos uploads a 3 MiB e a geração a duas requisições simultâneas por processo. Corpo excessivo é rejeitado antes do parse multipart quando o tamanho é conhecido, e também durante a leitura. Se o provedor gratuito limitar ou ficar indisponível, a API responde com erro temporário e `Retry-After` quando informado; não troca automaticamente para um modelo pago.

Esses controles ajudam a proteger a instância local contra uploads grandes e sobrecarga acidental. Eles não fornecem autenticação, rate limiting por usuário/IP nem coordenação entre processos; não exponha a API publicamente sem controles adicionais de proxy/infraestrutura.

## Demonstração

Use **Carregar exemplo de Docker Compose** na interface ou envie os arquivos de `samples/`. O limite é de cinco arquivos de texto, até 1 MiB cada e 3 MiB no total. Formatos aceitos: `.yml`, `.yaml`, `.conf`, `.nginx`, `.sh`, `.bash`, `.rules`, `.firewall`, `.env` e `.txt`. Os arquivos são analisados como texto e nunca executados. Os limites podem ser ajustados com `MAX_UPLOAD_BYTES`, `MAX_TOTAL_UPLOAD_BYTES`, `MAX_CONCURRENT_GENERATIONS` e `OPENROUTER_TIMEOUT_SECONDS`.

## Segurança e limitações

Antes do envio ao OpenRouter, o backend substitui valores em linhas cuja chave contém termos comuns de segredo (por exemplo `PASSWORD`, `TOKEN`, `API_KEY` ou `PRIVATE_KEY`). Isso é uma proteção de melhor esforço, não um scanner de segredos: revise configurações antes de enviar e não use credenciais reais em demonstrações. O serviço envia o conteúdo restante ao provedor configurado.

A extração de inventário é heurística. O conteúdo gerado por IA deve ser revisado antes de uso operacional, especialmente comandos, procedimentos de restore e estimativas de RTO/RPO. O sistema não executa comandos nem altera os arquivos enviados.

## Documentação

- [Arquitetura e fluxo de dados](docs/architecture.md)
- [Segurança, privacidade e limites conhecidos](docs/security-and-privacy.md)
- [Guia de desenvolvimento e extensão](docs/development.md)

## Testes e build

```bash
pytest
cd web && npm run build
```
