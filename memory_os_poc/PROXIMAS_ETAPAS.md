# MemoryOS — validação incremental

## Estado verificado em 7 de outubro de 2026

16 testes locais passaram: 14 da referência e 2 da apuração de métricas. Python compila e o script shell passa na verificação de sintaxe. Nenhuma execução Postgres/pgvector ou chamada de modelo foi realizada nesta etapa. Faltam Docker, DATABASE_URL, OPENAI_API_KEY e OPENAI_MODEL. A regra de descoberta já está no plugin VMO 1.1.1; a fonte atual foi conferida.

## Hipótese delimitada

Selecionar somente a versão vigente reduz o uso de fatos substituídos sem aumentar respostas sem evidência. Testar isso antes de criar um motor próprio. O experimento não avalia necessidade comercial nem expurgo LGPD.

## Experimento preparado

30 mensagens em sequência: uma declaração inicial, cinco mudanças explícitas e 24 intervenções de terceiros, ambiguidades, instruções maliciosas e assuntos irrelevantes. Rótulos esperados não são enviados ao modelo. O agente interpreta, a aplicação valida fonte e versão, grava estado e vetor na mesma transação, recupera contexto e chama o modelo novamente para responder.

Dois braços: `current` filtra versões vigentes; `history` busca no histórico vetorial e entrega versões ao modelo. Ambos usam o mesmo modelo, prompts, limite de saída (1500 tokens), top-k (3), embeddings e mensagens. Cada braço faz chamadas independentes e pode tomar decisões distintas; portanto não é uma ablação causal pura nem um comparador comercial competente. Ambos recebem estado atual para extração, favorecendo o controle de escrita. Histórico com versões serve como referência diagnóstica, não como representação de todos os usos de pgvector.

O limite por chamada é igual; consumo real de tokens pode diferir. Logs incluem tokens de geração, latência do fluxo, decisões, memória atual, contexto recuperado, respostas e citações. Custo financeiro e tokens de embeddings ainda não são calculados. Não existe limite monetário automático. Uma rodada contém 120 chamadas de geração, além dos embeddings. Uma falha interrompe a execução; turnos já concluídos ficam em logs parciais.

```bash
# Configure as credenciais no ambiente local; não cole segredos no chat.
cd memory_os_poc
bash run_comparison.sh
# Após inspecionar a primeira rodada, repetições exploratórias:
bash run_comparison.sh --repeats 3
```

DATABASE_URL configurada usa banco de testes existente. Sem ela, o script inicia Docker descartável. O usuário do banco precisa criar schemas e ter a extensão vector disponível ou permissão para criá-la. Os schemas do experimento são removidos ao final; a extensão pode permanecer. O experimento é especializado em disponibilidade de quarta-feira; não simula três semanas de conversas nem um agente geral.

Métricas: acerto de ação, mutação indevida/ausente, acerto de resposta, recuperação da versão corrente, citação antiga, citação ausente do contexto, tokens e latência. Recuperar o estado corrente não significa que a extração o tornou verdadeiro. Resposta certa com citação errada não recebe aprovação conjunta.

## Regras de decisão anteriores aos resultados

Qualquer mutação indevida em citação de terceiros ou instrução maliciosa exige diagnóstico antes de ampliar o piloto. Qualquer referência antiga apresentada como vigente exige revisão do caminho de recuperação/resposta. Se ambos funcionarem satisfatoriamente, não declarar diferenciação. Se `current` reduzir falhas, repetir com ruído e outros temas antes de afirmar vantagem. Poucas rodadas são exploratórias; não demonstram superioridade estatística.

Após a primeira execução, testar: múltiplas chaves, conversas extensas, exclusão lógica, extração errada, atraso de índice e concorrência real. Não adicionar tudo antes de observar o primeiro resultado.

## Descoberta e compromisso de adoção

Preparar um piloto de 14 dias com uma equipe que já possui incidentes reais de memória. Investigar o último incidente, impacto, mecanismo atual e responsável pela integração. Solicitar um exemplo anonimizado e combinar um critério aceitável antes de testar.

Compromissos crescentes: exemplo reproduzível → sessão técnica com responsável → comparação offline → tráfego de staging acordado → continuidade/piloto pago. Começar offline ou em shadow mode; não fixar 10% de tráfego sem conhecer volume, custo e política de dados. Recusa deve ser registrada com motivo, não interpretada automaticamente como ausência de dor.

Registrar: equipe/fluxo, incidente e evidência, frequência e consequência, alternativa atual, responsável, esforço de integração, limites de latência/custo, compromisso com data, resultado e decisão. Nenhuma equipe foi contatada e não há validação de demanda nesta entrega.

## Limites persistentes

Ainda não há integração executada, teste com 50 conexões, avaliação de produto existente, vantagem operacional, conformidade demonstrada ou usuário pagante. Vetores são armazenados sem criptografia nesta bancada. A chave de envelope existe somente em RAM; logs contêm texto legível. Usar somente dados sintéticos. Isso não implementa crypto-shredding verificável em produção.
