# ForgeDesk — Direcionamento do Produto e Modelo de Gates

> Documento de direcionamento técnico/produto.  
> Objetivo: definir claramente o que o ForgeDesk pretende ser e como deve atuar ao receber tarefas em linguagem natural, coordenar agentes e entregar trabalho técnico com controle.

---

## 1. Definição do ForgeDesk

O **ForgeDesk** é uma plataforma de coordenação autônoma de trabalho técnico com IA.

O usuário descreve uma tarefa em linguagem natural. O ForgeDesk transforma essa intenção em escopo, planejamento, execução coordenada por agentes, revisão e entrega controlada.

Ele não deve ser tratado apenas como um chat, uma IDE, um executor de código ou um clone de ferramentas como Cline, OpenHands, Aider, Codex ou Claude Code.

A função principal do ForgeDesk é atuar como uma **mesa de controle técnica**: entender o pedido, organizar o trabalho, decidir quando acionar agentes, controlar qualidade, evitar desvios e entregar uma conclusão confiável.

---

## 2. Tese central do produto

A tese do ForgeDesk é:

> **O usuário define o objetivo. O ForgeDesk gerencia a complexidade.**

Isso significa que o usuário não precisa saber como dividir uma tarefa, qual agente deve atuar, em qual ordem executar, quando revisar ou quando corrigir.

O ForgeDesk deve assumir esse papel internamente.

O usuário fornece uma intenção como:

```text
Quero inserir a funcionalidade de rastreamento de pacotes do Correio.
```

O ForgeDesk deve transformar essa intenção em uma tarefa tecnicamente executável, coordenar o fluxo e entregar o resultado final.

---

## 3. O que o ForgeDesk pretende ser

O ForgeDesk pretende ser uma plataforma capaz de:

- receber tarefas em linguagem natural;
- identificar se a tarefa está clara ou ambígua;
- fazer perguntas quando faltar escopo;
- consolidar um briefing técnico;
- decompor tarefas grandes em blocos menores;
- escolher agentes adequados para cada etapa;
- executar de forma incremental;
- revisar resultados contra o escopo aprovado;
- corrigir falhas quando possível;
- bloquear ou pedir decisão humana quando necessário;
- entregar um resumo final objetivo;
- preservar decisões úteis para tarefas futuras.

O ForgeDesk deve funcionar como um coordenador técnico autônomo, não como um executor cego de prompts.

---

## 4. O que o ForgeDesk não deve ser

O ForgeDesk não deve tentar ser:

- apenas uma interface para chamar agentes;
- apenas um chat com histórico;
- apenas um painel de execução;
- apenas uma automação de Git;
- um agente que sai programando sem validar escopo;
- uma ferramenta que executa qualquer tarefa imediatamente;
- um sistema que expõe toda a complexidade interna ao usuário;
- uma fábrica multiagente caótica sem controle de escopo e qualidade.

A existência de agentes, modelos, executores ou integrações não é o diferencial central. O diferencial é a **coordenação controlada do trabalho técnico**.

---

## 5. Experiência esperada do usuário

A experiência ideal deve ser simples:

```text
Usuário envia uma tarefa
→ ForgeDesk entende ou faz perguntas
→ ForgeDesk planeja
→ ForgeDesk coordena agentes
→ ForgeDesk revisa
→ ForgeDesk entrega o resultado
```

O usuário não deve precisar acompanhar manualmente cada subtarefa interna, cada agente ou cada decisão operacional.

Ele só deve ser interrompido quando houver:

- falta de informação relevante;
- ambiguidade de escopo;
- decisão de produto;
- risco técnico significativo;
- bloqueio externo;
- ação sensível que exija confirmação.

---

## 6. Princípio dos gates

Os **gates** são pontos de decisão do ForgeDesk.

Eles servem para impedir que o sistema avance de forma prematura, confusa ou arriscada.

Cada gate responde uma pergunta objetiva:

> **O ForgeDesk já tem segurança suficiente para avançar para a próxima etapa?**

Se sim, o fluxo continua.

Se não, o ForgeDesk deve:

- fazer perguntas;
- pedir confirmação;
- ajustar o escopo;
- decompor a tarefa;
- acionar outro agente;
- bloquear;
- ou pedir intervenção humana.

Os gates não devem virar burocracia visível. Eles são mecanismos internos de controle.

---

## 7. Fluxo macro do ForgeDesk

Fluxo conceitual completo:

```text
1. Entrada da tarefa
2. Qualificação
3. Briefing consolidado
4. Decomposição interna
5. Avaliação de risco
6. Estratégia de execução
7. Seleção/coordenação de agentes
8. Execução incremental
9. Controle de desvio
10. Validação por bloco
11. Integração final
12. Review contra briefing
13. Correção, se necessário
14. Entrega final
15. Memória de decisão
```

Esse fluxo pode ser adaptado conforme a complexidade da tarefa. Nem toda tarefa precisa passar por todos os gates com o mesmo peso.

---

# 8. Modelo de Gates

## Gate 1 — Qualificação da tarefa

### Definição

Etapa inicial onde o ForgeDesk avalia se a solicitação do usuário está clara o suficiente para virar trabalho técnico.

### Pergunta central

```text
Essa tarefa está suficientemente entendida para ser planejada ou executada sem adivinhação perigosa?
```

### Quando acionar

Sempre que o usuário inserir uma nova tarefa.

### Saídas possíveis

```text
- tarefa clara o suficiente → avançar para planejamento;
- tarefa incompleta → fazer perguntas de escopo;
- tarefa ambígua ou arriscada → pedir decisão humana;
- tarefa inviável no estado atual → bloquear ou explicar impedimento.
```

### O que o ForgeDesk deve descobrir

- objetivo real da tarefa;
- usuário afetado;
- escopo incluído;
- escopo excluído;
- fluxo esperado;
- regras principais;
- exceções;
- integrações envolvidas;
- critérios de aceite;
- expectativa de MVP ou versão completa.

### Exemplo

Pedido:

```text
Quero inserir a funcionalidade de rastreamento de pacotes do Correio.
```

Resposta adequada:

```text
Antes de acionar os agentes, preciso fechar o escopo.

1. O rastreamento será apenas dos Correios ou deve considerar outras transportadoras futuramente?
2. Quem visualizará o rastreamento: cliente, administrador, vendedor ou todos?
3. O código de rastreio será cadastrado manualmente ou virá de outro sistema?
4. A primeira versão precisa mostrar só o status atual ou também o histórico completo?
5. Deve haver atualização automática ou apenas consulta manual?
6. Deve haver notificação quando o status mudar?
7. Para MVP, você aceita limitar a entrega a cadastrar código, consultar status, exibir histórico básico e tratar erros principais?
```

### Regra

O ForgeDesk não inicia execução autônoma sobre uma intenção vaga. Ele primeiro transforma a intenção em tarefa executável.

---

## Gate 2 — Decomposição interna da execução

### Definição

Depois que a tarefa estiver suficientemente entendida, o ForgeDesk avalia se ela deve ser executada como um único bloco ou quebrada em partes menores.

### Pergunta central

```text
Essa tarefa é grande ou complexa demais para ser executada com qualidade em um único bloco?
```

### Quando acionar

Quando a tarefa envolver múltiplas áreas, risco elevado, várias telas, múltiplos módulos, integrações externas ou mudanças com impacto amplo.

### Saídas possíveis

```text
- execução direta;
- decomposição em blocos internos;
- decomposição com pontos de validação;
- bloqueio até reduzir escopo.
```

### Regra de experiência

A decomposição é interna. O usuário não precisa sentir que fez várias tarefas separadas.

O usuário pediu um objetivo. O ForgeDesk pode dividir em 2, 5 ou 10 blocos, mas deve entregar uma experiência contínua.

### Exemplo interno

Pedido:

```text
Adicionar rastreamento de pacotes dos Correios.
```

Possível decomposição interna:

```text
1. Entender vínculo com pedidos.
2. Definir dados necessários.
3. Implementar consulta de rastreamento.
4. Exibir status no painel.
5. Exibir status para cliente, se estiver no escopo.
6. Tratar erros e indisponibilidade.
7. Revisar fluxo completo.
8. Preparar entrega final.
```

### Regra

O usuário define o objetivo. O ForgeDesk decide a divisão operacional.

---

## Gate 3 — Viabilidade e risco

### Definição

Etapa onde o ForgeDesk avalia se a tarefa pode ser executada com segurança no contexto atual.

### Pergunta central

```text
Existe algum risco, dependência ou impedimento que torne a execução insegura ou inviável?
```

### Itens avaliados

- dependência de credenciais;
- serviço externo indisponível;
- acesso insuficiente;
- impacto em dados sensíveis;
- risco de quebra em fluxo crítico;
- necessidade de decisão de produto;
- escopo grande demais;
- operação destrutiva;
- dependência de ambiente não configurado.

### Saídas possíveis

```text
- seguir;
- seguir com restrições;
- pedir confirmação;
- pedir informação;
- bloquear.
```

### Regra

Clareza de escopo não é suficiente. A tarefa também precisa ser segura e viável.

---

## Gate 4 — Estratégia de execução

### Definição

Etapa onde o ForgeDesk decide a abordagem de trabalho.

### Pergunta central

```text
Qual é a melhor forma de executar essa tarefa com menor risco e maior qualidade?
```

### Decisões possíveis

- executar como MVP ou versão completa;
- iniciar por backend, frontend, banco, testes ou revisão;
- usar execução única ou incremental;
- exigir validação a cada bloco;
- preservar compatibilidade;
- criar ou atualizar documentação;
- isolar mudanças por área;
- priorizar correção mínima ou refatoração controlada.

### Saída esperada

Uma estratégia operacional interna clara o suficiente para orientar os agentes.

### Regra

A estratégia deve seguir o briefing aprovado, não a preferência livre dos agentes.

---

## Gate 5 — Seleção e coordenação de agentes

### Definição

Etapa onde o ForgeDesk decide quais agentes ou papéis técnicos devem atuar.

### Pergunta central

```text
Quais competências são necessárias para concluir essa tarefa?
```

### Possíveis papéis

- planejador;
- executor;
- revisor;
- fixer;
- reporter;
- especialista de domínio, se necessário;
- agente de banco;
- agente de frontend;
- agente de backend;
- agente de testes.

### Regra

O usuário não precisa escolher agentes. O ForgeDesk escolhe internamente conforme a necessidade da tarefa.

### Saída esperada

Um plano de coordenação: quem faz o quê, em qual ordem e sob quais limites.

---

## Gate 6 — Controle de desvio de escopo

### Definição

Durante a execução, o ForgeDesk monitora se os agentes estão respeitando o briefing.

### Pergunta central

```text
O trabalho executado ainda corresponde ao que foi pedido e aprovado?
```

### Exemplos de desvio

- agente começa a refatorar módulo fora do escopo;
- agente adiciona funcionalidade não solicitada;
- agente altera arquitetura sem necessidade;
- agente troca tecnologia sem aprovação;
- agente modifica arquivos não relacionados;
- agente resolve um problema diferente do pedido.

### Saídas possíveis

```text
- continuar;
- corrigir rota;
- reverter ou descartar parte;
- pedir aprovação humana;
- bloquear.
```

### Regra

Agentes não devem expandir escopo por conta própria.

---

## Gate 7 — Validação incremental

### Definição

Cada bloco interno executado deve ser validado antes do próximo avanço relevante.

### Pergunta central

```text
Este bloco interno foi concluído corretamente antes de avançar?
```

### Itens validados

- objetivo do bloco;
- arquivos alterados;
- coerência com briefing;
- erros aparentes;
- critérios de aceite locais;
- compatibilidade com blocos anteriores.

### Regra de experiência

A validação é interna. O usuário só deve ser informado se houver falha, bloqueio ou decisão necessária.

### Benefício

Evita que o sistema acumule várias decisões ruins e descubra problemas apenas no final.

---

## Gate 8 — Integração final

### Definição

Depois que os blocos internos forem executados, o ForgeDesk valida se o conjunto funciona como uma entrega única.

### Pergunta central

```text
As partes implementadas funcionam juntas e cumprem o objetivo original?
```

### Itens avaliados

- coerência entre blocos;
- fluxo ponta a ponta;
- compatibilidade entre backend, frontend, dados e integrações;
- ausência de alterações conflitantes;
- aderência ao escopo aprovado.

### Saídas possíveis

```text
- seguir para review final;
- acionar fix;
- pedir decisão humana;
- bloquear.
```

### Regra

Não basta cada parte funcionar isoladamente. A entrega precisa funcionar como produto.

---

## Gate 9 — Review contra o briefing

### Definição

Revisão final orientada pelo briefing consolidado e pelo plano aprovado.

### Pergunta central

```text
O que foi entregue corresponde ao que foi combinado?
```

### O review deve verificar

- objetivo atendido;
- escopo respeitado;
- critérios de aceite cumpridos;
- riscos tratados;
- exceções consideradas;
- alterações fora do escopo;
- pendências claras;
- qualidade mínima da entrega.

### Saídas possíveis

```text
- aprovado;
- precisa de fix;
- bloqueado;
- precisa de decisão humana.
```

### Regra

Review não deve ser genérico. Ele deve comparar pedido, briefing, plano e resultado.

---

## Gate 10 — Entrega e relatório final

### Definição

Etapa onde o ForgeDesk consolida o resultado para o usuário.

### Pergunta central

```text
Como comunicar a entrega de forma clara, objetiva e útil?
```

### O relatório deve conter

- status final;
- o que foi feito;
- o que ficou fora;
- validações realizadas;
- pendências;
- riscos conhecidos;
- necessidade de ação manual;
- próxima ação recomendada.

### Regra de experiência

O usuário não precisa receber a decomposição completa da execução, salvo quando isso for útil para entender decisões, pendências ou bloqueios.

### Exemplo de entrega

```text
Funcionalidade de rastreamento implementada e revisada.

Incluído:
- cadastro de código de rastreio no pedido;
- consulta de status dos Correios;
- exibição de histórico básico;
- tratamento de código inválido e falha externa.

Fora do escopo desta entrega:
- notificações automáticas;
- suporte a outras transportadoras.

Validação:
- fluxo principal revisado;
- casos de erro principais considerados.

Próxima ação recomendada:
validar a funcionalidade em ambiente local/homologação.
```

---

## Gate 11 — Memória de decisão

### Definição

Após a conclusão, o ForgeDesk registra decisões úteis para futuras tarefas no mesmo projeto.

### Pergunta central

```text
Quais decisões desta tarefa devem ser lembradas para evitar repetição ou inconsistência no futuro?
```

### Exemplos de memória útil

- rastreamento começa apenas com Correios;
- notificações ficaram fora do MVP;
- cliente vê status na página do pedido;
- administrador cadastra código manualmente;
- atualização automática ficou para etapa futura.

### Regra

A memória deve registrar decisões, não ruído operacional.

### Benefício

O ForgeDesk passa a ganhar contexto do projeto ao longo do tempo, reduzindo perguntas repetidas e aumentando consistência.

---

# 9. Categorias dos gates

## Pré-execução

Gates que impedem execução prematura:

```text
1. Qualificação
2. Decomposição
3. Viabilidade e risco
4. Estratégia de execução
5. Seleção de agentes
```

## Durante execução

Gates que controlam qualidade e escopo:

```text
6. Controle de desvio de escopo
7. Validação incremental
8. Integração final
```

## Pós-execução

Gates que garantem conclusão e aprendizado:

```text
9. Review contra briefing
10. Entrega e relatório final
11. Memória de decisão
```

---

# 10. Como o ForgeDesk deve decidir se pergunta ou executa

O ForgeDesk não deve perguntar por padrão nem executar por impulso.

Ele deve classificar a tarefa.

## Executar ou planejar direto quando

- o objetivo está claro;
- o escopo é pequeno;
- não há decisão de produto pendente;
- os critérios de aceite são evidentes;
- o risco é baixo;
- a ação é reversível ou controlada.

## Perguntar antes quando

- o pedido tem múltiplas interpretações;
- há decisão de produto;
- há impacto em usuário final;
- há integração externa;
- há risco de dados;
- a entrega pode variar muito conforme o escopo;
- o MVP não está claro;
- a tarefa envolve comportamento de negócio.

## Bloquear ou pedir aprovação quando

- houver ação destrutiva;
- houver risco de perda de dados;
- faltar credencial;
- o ambiente não permitir execução;
- o agente precisar sair do escopo;
- a tarefa depender de decisão humana.

---

# 11. Autonomia esperada

O ForgeDesk deve ser autônomo na coordenação, mas não irresponsável na decisão.

Ele pode decidir sozinho:

- decompor uma tarefa;
- ordenar blocos;
- escolher agentes;
- revisar resultados;
- acionar correção de falha objetiva;
- consolidar relatório;
- registrar decisões.

Ele deve pedir intervenção quando houver:

- ambiguidade de produto;
- mudança de escopo;
- risco alto;
- operação destrutiva;
- credencial ausente;
- decisão que afete comportamento esperado pelo usuário final.

---

# 12. Princípios de comportamento

## Clareza antes de execução

Nenhum agente deve receber uma tarefa vaga se o ForgeDesk identificar que isso pode gerar retrabalho.

## Complexidade invisível

O ForgeDesk pode dividir internamente uma tarefa grande, mas o usuário deve receber uma experiência contínua.

## Escopo como contrato

O briefing aprovado deve orientar execução, review e entrega.

## Agente não decide sozinho

Agentes executam papéis. O ForgeDesk coordena, valida e decide avanço.

## Review orientado ao pedido

A entrega deve ser comparada contra o que foi combinado, não apenas contra ausência de erro.

## Interrupção responsável

Quando houver risco, bloqueio ou decisão pendente, o ForgeDesk deve parar e pedir intervenção.

## Memória útil

Decisões relevantes devem ser preservadas para reduzir repetição e manter consistência.

---

# 13. Exemplo completo de atuação

## Entrada do usuário

```text
Quero inserir a funcionalidade de rastreamento de pacotes do Correio.
```

## Gate 1 — Qualificação

ForgeDesk identifica ambiguidade e pergunta:

```text
Antes de acionar os agentes, preciso fechar o escopo.

1. Quem visualizará o rastreamento?
2. O código será cadastrado manualmente ou virá de outro sistema?
3. A primeira versão precisa mostrar status atual ou histórico completo?
4. Deve haver atualização automática?
5. Deve haver notificação?
6. Para MVP, aceita limitar a entrega a cadastro do código, consulta de status, histórico básico e tratamento de erro?
```

## Briefing consolidado

Após resposta do usuário:

```text
Tarefa:
Adicionar rastreamento de pacotes dos Correios ao módulo de pedidos.

Escopo:
- permitir cadastrar código de rastreio;
- consultar status;
- mostrar histórico básico;
- tratar código inválido;
- tratar indisponibilidade externa.

Fora do escopo:
- notificações automáticas;
- outras transportadoras;
- atualização em background.

Critérios de aceite:
- pedido com código válido mostra status;
- pedido sem código mostra estado vazio;
- código inválido mostra mensagem clara;
- falha externa não quebra o fluxo.
```

## Gate 2 — Decomposição

ForgeDesk divide internamente:

```text
1. Dados e vínculo com pedido.
2. Consulta de rastreamento.
3. Exibição no painel.
4. Tratamento de erros.
5. Review final.
```

## Execução interna

O ForgeDesk coordena os agentes sem expor cada bloco como uma nova tarefa ao usuário.

## Entrega final

```text
Funcionalidade de rastreamento implementada e revisada.

Incluído:
- vínculo de código de rastreio com pedido;
- consulta de status dos Correios;
- exibição de histórico básico;
- tratamento de erro para código inválido e falha externa.

Fora do escopo:
- notificações;
- outras transportadoras;
- atualização automática.

Próxima ação:
validar em ambiente local/homologação.
```

---

# 14. Direção final do produto

A direção do ForgeDesk deve ser:

> **Uma plataforma de coordenação de agentes técnicos que transforma tarefas em linguagem natural em entregas de software planejadas, executadas, revisadas e reportadas com controle de escopo e qualidade.**

O ForgeDesk deve se diferenciar por três capacidades principais:

```text
1. Entender antes de executar.
2. Dividir complexidade sem repassar essa complexidade ao usuário.
3. Revisar a entrega contra o briefing aprovado.
```

Se essas três capacidades forem fortes, o ForgeDesk deixa de ser apenas uma interface para agentes e passa a ser uma camada real de coordenação técnica.

---

# 15. Frase-guia

```text
ForgeDesk recebe uma intenção, transforma em tarefa executável, coordena agentes para realizar o trabalho e entrega um resultado revisado sem expor a complexidade interna ao usuário.
```
