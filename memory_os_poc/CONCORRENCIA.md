# Atualização da PoC

Schema corrigido: vínculo composto da projeção atual ao evento/memória/versão; nonces explicitamente não nulos; vínculo da sequência do outbox ao evento; timestamp renomeado para início da transação.

postgres_adapter.py implementa preparação (JSON, SHA256, AES-GCM) antes da transação; lock do tenant antes de todos os demais acessos; deduplicação antes de expected_version; escrita atômica de contador/evento/current/request/outbox; confirmação após commit. Não implementa worker Qdrant, KMS nem pool de produção. Tenant deve ser provisionado previamente e derivado da autenticação.

SemanticConflict retorna current_version: o agente deve reler o contexto e decidir/regerar a intenção. Não é diagnóstico de alucinação. Não atualizar expected_version automaticamente. Repetição de requisição confirmada usa mesma request_id e mesmos parâmetros. Falha de transporte com resultado incerto também deve preservar esses parâmetros.

Candidato vetorial antigo fornece memory_id; resolve_candidates recupera a versão atual como candidata para reranking, sem reutilizar o score antigo. Isso não garante descoberta de memórias novas ausentes do índice. Antes de prometer busca completa, implementar busca na projeção pendente e união/reranking em snapshot coerente, ou barreira explícita de indexação com timeout e retorno de incompletude. Nenhuma dessas duas opções está implementada.

Não há meta garantida de microssegundos. Medir espera por lock, duração da transação (incluindo commit), aquisição de conexão e latência total. Criptografia que dependa da versão atribuída dentro da transação exige outro protocolo; o envelope atual vincula tenant/evento definidos antes dela.

## Execução contra Postgres descartável

    python -m pip install -r requirements.txt
    DATABASE_URL='postgresql://...' python -m unittest test_postgres -v

O teste cria um schema aleatório e o remove ao final. Requer permissão para CREATE SCHEMA e capacidade de 50 conexões simultâneas. Cobre 50 atualizações conflitantes, 50 retries idênticos, rollback do contador, substituição de candidato e invalidação. Não cobre integração Qdrant, carga sustentada, crash/power loss, saturação de pool ou todas as violações de constraints.

## Evidência neste ambiente

14 testes da referência Python passaram novamente; módulos compilam. Postgres não instalado; tentativa de instalação bloqueada por permissões do ambiente. Testes test_postgres NÃO executados. Nenhum resultado de throughput ou latência real está disponível.

## Rodada de 7 de outubro: tentativa de execução real

psycopg e binários Postgres foram obtidos. Inicialização via pgserver bloqueada: useradd falhou, e os.setuid(65534) retorna Invalid argument. Docker ausente. Sem DATABASE_URL, a suíte Postgres falhou na preparação; zero testes de integração executados.

Para executar em máquina com Docker: bash run_postgres_tests.sh. O compose usa Postgres 16 descartável em RAM, publicado somente em localhost:55432; o script remove o container ao terminar. Credencial de teste, sem dados reais. Não usar para persistência.
