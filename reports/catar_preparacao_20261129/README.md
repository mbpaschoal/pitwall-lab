# Preparação do Catar 2026

**Estado atual: uma emissão local registrada para os 22 pilotos, com auditoria aprovada; publicação e aceite público ainda pendentes.**

A identidade revisada é `2026/22/losail`, meeting 1301 e classificação 11424. A largada oficial é 29/11 às 19h locais, 16h UTC; a publicação prospectiva exige ocorrer antes de 15h UTC. Calendário canônico e catálogo OpenF1 conferidos com FIA/F1.

A revisão visual da lista FIA documento 11 e da classificação final documento 38 confirmou 22 inscritos e sua correspondência exata à classificação canônica. Alonso usa 14; o sobrescrito 1 na lista não transforma o número em 141. Jak Crawford, número 34, é participante adicional de TL1 e não integra a população da classificação. Rafael Câmara, número 51, está na Haas e Ocon está ausente. Os driverIds permanecem os da fonte canônica.

A política passa a admitir apenas esse novo evento com revisão completa de inscritos. Os limites de tentativas, intervalo de duas horas e margem de uma hora são mantidos. O experimento P1 mantém seu escopo existente; nenhum modelo é treinado ou promovido.

## Capturas e barreiras

Os PDFs originais, hashes e horários reais de coleta estão em `sources/` e `roster-review.json`. A resposta canônica usada para conferir nomes, números e equipes está em `sources/qualifying-preflight.json`; não é uma emissão de previsão.

A coleta inicial obteve os três treinos e a classificação, com encerramento observado. A corrida continua sem resultado. Durante a preparação, a admissão foi alterada antes de a coleta anterior terminar. A barreira de código commitado rejeitou a tentativa por usar a configuração descoberta ainda não rastreada; nenhuma probabilidade foi gerada. A falha e a sequência estão preservadas em `initial-attempt-blocked/`, e a próxima tentativa real continua condicionada a 29/11 às 08:22:00.674446 UTC. O histórico não foi apagado ou reiniciado.

Esse bloqueio revelou um problema no escritor de diagnósticos: stderr em bytes gerava TypeError. A correção preserva e relança a falha original, além de gravar seu conteúdo legível. O teste de regressão comprova que nenhuma coleta preditiva é iniciada após o bloqueio. As demais barreiras científicas permanecem iguais.

## Estado de preparação

As 26 fontes/modelos/probabilidades previamente protegidos e o registro anterior foram reconferidos sem alterações. O registro poderá apenas acrescentar a nova emissão quando todas as barreiras forem satisfeitas. A preparação inicial não gerou previsão. A emissão local verificada está documentada abaixo; CI dos novos dados, publicação e aceite público são etapas posteriores.

## Emissão local verificada

A emissão `auto-prospectivo-losail-20261129T082201688271Z` foi registrada às `2026-11-29T08:22:20.318640Z`, com corte `2026-11-29T08:22:19.538968Z`. São 22 pilotos, sem resultados do alvo ou de GPs posteriores nas entradas. A auditoria independente passou: 26 arquivos anteriores preservados e as três declarações anteriores mantidas, com apenas a nova declaração acrescentada.

`emission-result.json` registra o produtor; `emission-audit.json` verifica os arquivos e a projeção; `attempt-history-after-emission.json` conserva as duas tentativas. O modelo SHA-256 continua `16718ea5c4a7f662e72f09d38b073e545df1bba5c64c87b2cc1a0973ad9116e3`. A arte de Rafael Camara está indisponível, sem impedir sua probabilidade; nenhuma face de outro piloto foi usada.

A validação de CI anterior à emissão passou (execução 46237411603). A CI dos novos dados, a publicação e o aceite no host público ainda são etapas separadas e pendentes neste registro local.
