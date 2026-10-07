# Executar a bancada no Windows

O pacote está pronto para rodar no computador; ainda não há resultado de integração. O ambiente de chat não permite iniciar Postgres local como usuário sem privilégios nem dispõe de Docker.

1. Instale Python 3.11+ com o launcher `py` e Docker Desktop com suporte a containers Linux. Abra Docker Desktop e aguarde o serviço iniciar. Se já tem essas ferramentas, não reinstale.
2. Extraia o ZIP. No PowerShell, entre na pasta `memory_os_poc`.
3. Execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_windows.ps1
```

A opção ExecutionPolicy vale somente para esse processo. O script usa `.venv`, não instala dependências no Python global. Ele roda 16 testes locais e 3 testes Postgres, sendo dois com 50 conexões simultâneas. O banco é descartável, acessível somente por localhost:55432 e encerrado ao final, inclusive em caso de falha. A imagem é baixada na primeira execução; precisa de internet. A porta 55432 deve estar livre.

Resultado: `integration_results.json`. A execução termina com erro se algum teste falhar. Os testes reais cobrem uma atualização aceita/49 conflitos, 50 retries idempotentes e rollback/recuperação/invalidação. Não medem throughput sustentado nem produção. Compartilhe esse arquivo e eventual erro para analisarmos a próxima decisão. Use apenas dados sintéticos.

Se você já tem Postgres de testes, configure DATABASE_URL no ambiente local e execute o mesmo script. Nesse caso Docker não é necessário. Os testes criam e removem um schema isolado; use usuário com permissão para isso. Não use banco de produção.

## Depois de validar o banco

Configure OPENAI_API_KEY e OPENAI_MODEL no ambiente local, sem publicar a chave no chat. Execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_windows.ps1 -AgentComparison
```

O parâmetro roda a integração novamente e depois o experimento de 30 mensagens em dois braços. São 120 chamadas de geração e embeddings, com cobrança na conta de API. Não há teto monetário automático. Resultados ficam em `comparison_results`.

O experimento ainda é especializado e exploratório. Ambos os braços fazem extrações independentes; diferenças não provam efeito causal puro nem superioridade comercial. Consulte PROXIMAS_ETAPAS.md para hipóteses, limites e critérios prévios.
