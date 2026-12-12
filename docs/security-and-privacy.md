# Segurança e privacidade

## Dados e fronteiras de confiança

Os arquivos selecionados são conteúdo não confiável. A API lê texto UTF-8, não executa scripts ou comandos, não persiste intencionalmente os originais e tenta remover valores em atribuições com nomes comuns de segredo antes de chamar o OpenRouter. A camada multipart pode manter dados temporariamente em spool durante a requisição. O conteúdo restante é enviado ao provedor externo para geração. O ZIP de exportação contém somente runbook, diagrama e inventário, não os arquivos de origem.

## Limites importantes

- A redação é baseada em expressões regulares; não é um detector de segredos e pode deixar passar credenciais em formatos não reconhecidos (por exemplo, valores codificados, blocos multilinha, chaves com nomes incomuns ou credenciais embutidas em URLs).
- O aviso visual informa quando uma redação foi detectada, mas não mostra uma comparação completa entre arquivo original e texto enviado.
- A API ainda não tem autenticação, autorização ou rate limiting por usuário/IP. Há limite de tamanho do corpo e de uploads agregados, além de um semáforo de concorrência em memória para geração; esse semáforo é por processo e não substitui controles de borda em uma instalação distribuída. CORS restringe navegadores compatíveis, mas não impede chamadas diretas.
- A resposta do modelo é conteúdo não confiável. O prompt pede cautela, porém a aplicação não valida comandos, fatos, RTO/RPO ou sintaxe Mermaid antes de exibir ou exportar.
- O Mermaid é renderizado com `securityLevel: "strict"`; ainda assim, mantenha dependências atualizadas.
- O limite do corpo da geração é aplicado antes do processamento multipart quando `Content-Length` existe e durante a leitura quando o corpo é transmitido em partes. O limite total dos arquivos é aplicado também depois do parse multipart.
- Falhas de rede e rate limits do modelo retornam erro temporário com `Retry-After` quando informado pelo provedor; o backend não tenta fallback para outro modelo.

## Uso seguro

1. Não envie credenciais reais, chaves privadas, dados pessoais ou configurações confidenciais. Use placeholders.
2. Revise as configurações antes do upload e valide qualquer comando, procedimento de restore e estimativa de recuperação com o responsável pelo serviço.
3. Mantenha a API vinculada a `127.0.0.1` em desenvolvimento. Não publique a API ou Vite em uma rede confiável sem implementar autenticação, limites de requisição, TLS e políticas de retenção adequadas.
4. Proteja `.env`; ele é ignorado pelo Git. Nunca inclua a chave OpenRouter no frontend.

## Próximas medidas antes de uso compartilhado/produção

- Adicionar autenticação/autorização, rate limiting por usuário/IP e limites de concorrência distribuídos antes de qualquer exposição pública.
- Permitir revisar explicitamente o texto sanitizado antes do envio externo, ou oferecer modo local sem provedor.
- Adotar um scanner de segredos dedicado e testes com formatos representativos; manter a orientação de nunca confiar em redaction automática.
- Validar a estrutura do Markdown/diagrama e separar claramente instruções observadas de recomendações geradas.
- Definir política de retenção, logging sem conteúdo de upload e resposta a erros do provedor.
