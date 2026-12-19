# Visão e Escopo do Projeto — Sistema de Evolução CS2

## Objetivo
Criar um sistema de evolução para jogadores de Counter-Strike 2 (CS2) que analisa partidas (`.dem`), identifica gargalos reais de desempenho com baixo risco de falsos positivos e recomenda conteúdos curados do YouTube (com timestamps) e rotinas práticas para melhorar no jogo.

## Abordagem no MVP
- **Processamento local:** O parser de `.dem` roda na máquina do usuário (`demoparser2`) e envia apenas um JSON enxuto com observações tipadas ao backend, evitando custos altos de servidor e armazenamento de replays pesados.
- **Curadoria de vídeos:** Vídeos de criadores/coaches são catalogados manualmente com apoio do Gemini no YouTube (extração de tópicos, mapas, fundamentos e timestamps), gerando um banco de recomendações confiáveis.
- **Motor conservador:** Regras determinísticas com contexto de round/economia, filtros de elegibilidade e evidências (`round`, `tick`) para evitar diagnósticos injustos.

## Fora do Escopo no MVP
- Servidores dedicados próprios de CS2 com plugins customizados.
- Modelos pesados de Machine Learning no início.
- Funcionalidades complexas de times/campeonatos antes de validar o diagnóstico individual.

## Monetização (A Validar Após Validação de Uso)
- Explorar alternativas além da assinatura mensal tradicional (ex.: pacotes de créditos via Pix sem mensalidade, afiliados, parcerias com criadores/lojas e comissão de coaching), priorizando primeiro a utilidade real da ferramenta.

## Fluxo Ponta a Ponta do MVP
1. O jogador seleciona um arquivo `.dem` local em sua máquina.
2. O parser local (`demoparser2`) extrai dados relevantes da partida e gera um JSON enxuto de observações tipadas.
3. O motor determinístico conservador avalia o JSON considerando contexto de round/economia e filtros de elegibilidade, produzindo diagnósticos com evidências (`round`, `tick`).
4. Cada diagnóstico é associado a recomendações práticas e trechos curados do YouTube com timestamps exatos.

## Critérios de Sucesso do MVP
- Baixa taxa de falsos positivos percebida pelos jogadores (diagnósticos justificáveis por `round` e `tick`).
- Tempo de processamento local rápido e sem upload de arquivos `.dem` brutos.
- Recomendações acionáveis ligando o erro observado no replay ao trecho exato de estudo/treino.
