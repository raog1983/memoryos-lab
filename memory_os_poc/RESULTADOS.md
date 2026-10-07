# Resultados — 07/10/2026

Comando: `python3 -m unittest -v test_model.py`

Resultado: 14 testes executados, 14 aprovados.

8 testes de domínio: atualização com candidato vetorial antigo e fallback por chave; retry; conflito de idempotência; invalidação; isolamento; conflito de versão; restauração de cópia de estado; concorrência em RAM com um vencedor.

6 testes criptográficos: roundtrip; geração/tamanho de nonce; vinculação tenant/evento; adulteração; rewrap sem mudança no payload; versão desconhecida.

Limites: não houve Rust, Postgres, Qdrant, KMS, agente LLM, queda de processo ou benchmark. O tempo da suíte não mede latência do produto. schema.sql não foi executado. A PoC valida regras delimitadas, não prontidão para produção.
