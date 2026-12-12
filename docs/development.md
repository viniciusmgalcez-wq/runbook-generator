# Guia de desenvolvimento

Consulte o [README](../README.md) para instalar dependências e executar API e interface.

## Organização

```text
app/
  main.py                 API e limites de upload
  parsers/detect.py       detecção e extração de metadados
  llm/openrouter.py       integração e contrato de geração
  export/archive.py       criação de ZIP
tests/                    testes de parser, API, redação e exportação
web/src/                  aplicação React e estilos
samples/                  configurações fictícias de demonstração
docs/                     arquitetura, segurança e este guia
```

## Adicionar ou alterar um parser

1. Atualize `detect_type` em `app/parsers/detect.py` sem executar o conteúdo de entrada.
2. Escreva um extractor que devolva apenas metadados serializáveis e sem valores de segredo.
3. Registre o extractor em `analyze_file` e adicione amostras/testes em `tests/test_parsers.py`.
4. Se a informação alterada mudar o contexto enviado ao modelo, revise o prompt em `app/llm/openrouter.py`.

Mantenha os extratores tolerantes a conteúdo inválido: arquivos submetidos pelo usuário não devem derrubar toda a requisição por um campo inesperado.

## Contrato de geração

O prompt solicita seis seções fixas em português. Recomendações e RTO/RPO devem ser identificados como estimativas; comandos devem ser limitados à evidência presente nas configurações. Mudanças no contrato devem atualizar este documento e testes adequados.

## Verificações

```bash
.venv/bin/pytest
cd web && npm run build
```

Testes que exercitam chamadas externas devem substituir `generate_runbook`; não use uma chave real em testes automatizados.
