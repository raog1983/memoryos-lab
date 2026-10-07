# MemoryOS — primeira PoC de regras de memória

Criado em 07/10/2026. A infraestrutura RocksDB permanece fora desta PoC.

## Entrega e limites

`model.py` é uma referência executável em Python das regras propostas, não o
middleware Rust final. O ambiente não oferece cargo/rustc, PostgreSQL ou Qdrant.
O modelo usa RAM e um lock global: seu teste concorrente não comprova concorrência
ou durabilidade do Postgres. Checkpoint/restore é cópia de estado, não crash recovery.
O índice atrasado é representado por candidatos antigos, sem servidor vetorial.
Não houve benchmark nem avaliação de LLM. UUID4 é usado na referência; identidade
não determina ordenação. A implementação final pode usar UUIDv7.

## Regra de domínio

`memory_id` identifica a preferência estável; `event_id` identifica uma mudança.
Append cria, update acrescenta versão e invalidate encerra a memória ativa.
Eventos anteriores continuam no histórico. Uma memória invalidada não é reativada
implicitamente. A atualização requer expected_version. O request_id permite retry
idempotente e rejeita reutilização com conteúdo diferente.

O tenant deve vir da autenticação no middleware real, não ser aceito como prova
de autorização por ter sido enviado no corpo da requisição.

## Consulta

Candidatos vetoriais antigos são descartados ao conferir a projeção autoritativa.
Preferências conhecidas são buscadas diretamente por chave, mesmo antes da
indexação. Isso comprova apenas o caso estruturado de disponibilidade às quartas;
não garante recuperação semântica geral nem identificação automática da intenção.

A garantia refere-se à leitura iniciada após a confirmação do commit. Para uma
ação externa de agendamento, revalidar as versões antes da ação; coordenar mudanças
concorrentes e efeitos externos exige protocolo adicional.

## Criptografia

AES-256-GCM com DEK aleatória, nonces aleatórios de 12 bytes e AAD vinculada a
tenant/evento/finalidade/versão. O envelope inclui key_id e nonces. Rewrap altera
a proteção da DEK sem alterar o ciphertext do payload. Para N registros, a
rotação continua O(N). Chaves antigas ainda abrem envelopes antigos; não há
revogação global automática. Isso não simula KMS nem comprova crypto-shredding.
Python não oferece aqui a política de limpeza de memória de secrecy/zeroize;
esta referência não deve processar segredos reais em produção. Payloads ficam
em claro no modelo de domínio, separado dos testes do envelope.

## Executar

Python 3.10+ e cryptography são necessários.

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest -v test_model.py
```

## PostgreSQL

schema.sql propõe tabelas e protocolo transacional. Não é um adaptador completo
e não foi executado. O lock da linha tenant_state deve permanecer até o commit,
incluindo evento, estado atual, idempotência e outbox. Não usar nextval isolado
como prova de ordem de commit. Identidade da preferência e integridade entre
projeção/evento devem ser verificadas pela API transacional e permissões.

## Próximo passo

Implementar writer e reader com Postgres real, aplicar migração em banco isolado
e repetir os testes com duas conexões concorrentes, rollback e reinício do processo.
Depois integrar Qdrant, injetar atraso/falhas e testar replay, leases e exclusão.
Só depois portar o domínio validado para Rust e integrar um agente.
