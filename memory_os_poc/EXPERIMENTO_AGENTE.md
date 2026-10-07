# Experimento com LLM real — preparado, não executado

Objetivo: observar seis declarações (estado inicial e cinco inversões) sobre disponibilidade na quarta-feira. O modelo recebe texto e estado atual, propõe append/update/noop/clarify; aplicação valida citação literal e expected_version. A resposta final usa somente contexto recuperado por pgvector e conferido contra o estado vigente. Cada decisão, fonte, resposta, ID e latência é registrado em agent_results.json.

Executar em máquina com Docker: configurar OPENAI_API_KEY e OPENAI_MODEL no ambiente local; bash run_agent_experiment.sh. Não enviar a chave pelo chat. Requer acesso HTTPS à API OpenAI e gera cobrança de API. Para a sequência básica, até 12 chamadas de resposta e 12 de embeddings por execução, sem retries automáticos. Modelo é escolhido pelo operador e registrado no resultado.

Imagem pgvector/pgvector:pg16, banco descartável em tmpfs, porta somente localhost. Schema isolado removido ao final; resultado contém apenas dados sintéticos. CREATE EXTENSION requer permissão no banco descartável. Chave criptográfica é efêmera por execução. Não é uma implantação ou API pública.

Escopo deliberadamente pequeno: um tenant, uma memória de domínio fixo, sem índice ANN, embedding preparado antes da transação, e commit atômico da memória/vetor no mesmo banco. Não existe janela de geração assíncrona nessa variante; ela deverá ser testada separadamente. Fontes originais são preservadas no payload cifrado; citação literal não prova interpretação verdadeira. Nenhuma garantia de expurgo LGPD, resistência a MINJA ou produto de arbitragem geral é estabelecida.

Esse experimento NÃO substitui a avaliação de 30 cenários variados, histórico longo ou uso real. Próxima extensão, após observar o primeiro resultado: ruído entre mudanças, relato sobre terceiro, exceção temporária, ambiguidade e instrução maliciosa citada. Casos sintéticos diagnosticam regressões; sessões reais observam falhas que não antecipamos. Registrar o erro da interpretação separadamente da persistência e resposta; não chamar erro de versão de alucinação.

Baseline futuro: mesma sequência, modelo e orçamento, usando histórico sem middleware. A sequência inicial isolada sem comparador não demonstra vantagem competitiva. Rodar dias a fio sem casos rotulados tampouco identifica sozinho a causa de uma falha.

Evidência em 07/10/2026: sintaxe Python e shell verificadas; 14 testes da referência passam. Pré-verificação interrompeu a execução por ausência de DATABASE_URL, OPENAI_API_KEY e OPENAI_MODEL. Não há Docker disponível aqui. ZERO chamadas de LLM/embeddings e ZERO testes contra Postgres foram executados.
