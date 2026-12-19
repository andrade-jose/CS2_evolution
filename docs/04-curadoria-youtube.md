# Curadoria de Conteúdos e Recomendações (Sprint 3)

> **Status:** Catálogo v`0.2.0` ativo (`catalog_schema_version: "1.0.0"`, `recommendation_schema_version: "1.0.0"`), com 27 entradas curadas (16 vídeos do YouTube + 11 rotinas/guias base).

## Fluxo de Curadoria
1. **Seleção de fontes:** priorizar criadores e coaches confiáveis de CS2 com explicações claras e aplicáveis (ex.: `TACOCS`, `DNX - CSGO`, `DEVIL`, `voocsgo`).
2. **Extração assistida:** utilizar o Gemini no YouTube para mapear tópicos abordados, mapas, fundamentos e intervalos exatos de tempo (`start_sec`, `end_sec`).
3. **Validação humana:** revisar o trecho sugerido para confirmar que o timestamp leva diretamente à explicação ou exercício relevante antes de incluir no catálogo.
4. **Catálogo local versionado:** editar [curated_catalog.json](file:///d:/Projetos/CS2_evolution/src/cs2_agent/data/curated_catalog.json) (ou passar `--catalog <arquivo.json>` na CLI), validado estritamente pelo schema `CuratedCatalog` (`extra="forbid"`).

## Composição Atual do Catálogo (`catalog_version: "0.2.0"`)
- **16 vídeos reais do YouTube (`kind: "video"`):** curados para `RULE-MOV-001`, `RULE-TRD-001`, `RULE-OPN-001`, `RULE-UTL-001` e `RULE-ECO-001`, cobrindo mapas específicos (`de_mirage`, `de_dust2`, `de_cache`, `de_inferno`) e conteúdos gerais (`all`). Dos 16 vídeos, **11** possuem `start_sec` definido (**7** com intervalo fechado `start_sec`/`end_sec` e **4** apenas com `start_sec`) e **5** apontam para o vídeo completo (`start_sec: null`).
- **11 rotinas e guias base (`kind: "drill" | "guide"`, `url: null`):** preservados como suporte prático e fallback seguro (`"*"` em `gen-replay-review-guide-01`).

## Política Anti-Placeholder e Validações do Catálogo (`src/cs2_agent/catalog.py`)
- **Zero links inventados:** qualquer URL deve iniciar com `https://` ou `http://`, sem espaços, e tokens de placeholder (`example.com`, `dQw4w9WgXcQ`, `placeholder`, `todo`) são rejeitados na validação.
- **Exigência para vídeos:** entradas com `kind: "video"` **exigem** `url` válida; `drill` e `guide` aceitam `url: null`.
- **Timestamps consistentes e `build_timestamped_url()`:** quando `end_sec` for informado, `start_sec` é obrigatório e deve satisfazer `end_sec > start_sec`. Para links do YouTube (`youtube.com` / `youtu.be`), `build_timestamped_url()` preserva parâmetros existentes adicionando/substituindo `t=<start_sec>s` (`&t=...s` em `youtube.com/watch?v=...`, `?t=...s` em `youtu.be/...`) e retorna a URL original quando `start_sec` é `null`.
- **Mapeamento de campos no JSON:** utilizar os nomes estritos do schema `CatalogEntry` (`source` para o nome do canal/fonte, `map` para o mapa normalizado em lowercase, `side` em `CT | T | both`, `fundamental` coerente com a regra principal e `priority_weight` entre `1` e `100`).

## Taxonomia, Matching e Saída CLI (`src/cs2_agent/recommendations.py`)
- **Compatibilidade por mapa:** seleciona entradas cujo `map` coincide com o mapa da partida (ex.: `de_cache`) ou `"all"`.
- **Resolução em cascata:**
  1. Correspondência exata por `rule_id` (`priority.rule_id in entry.rule_ids`);
  2. Correspondência pelo mesmo `fundamental`;
  3. Fallback seguro `"*"` (`gen-replay-review-guide-01`).
- **Ordenação determinística:** mapa específico antes de `"all"`, `video` > `drill` > `guide`, maior `priority_weight`, e desempate alfabético por `id`.
- **Sem falsos positivos:** quando `DiagnosticReport.priorities` está vazio (`no_bottlenecks` ou `insufficient_data`), `groups` retorna vazio (`[]`) com `guidance_note` explícita.
- **Formatação no terminal (`format_recommendations`):** usa `include_header=True` no subcomando `recommend` (exibindo `Mapa`, `Jogador foco` e `Ruleset`) e `include_header=False` quando embutido ao final do `diagnose`, evitando duplicação de cabeçalho.

## Exemplo de Entrada `video` no Catálogo (`curated_catalog.json`)
```json
{
  "id": "vid-utl-001-devil-flash-1",
  "title": "Tuto : Maitriser les Flash sur CS2 #1 (Double clic, Instante, Facto, ...)",
  "source": "DEVIL",
  "kind": "video",
  "url": "https://www.youtube.com/watch?v=6Bdo4Cg5tQM",
  "start_sec": 170,
  "end_sec": 675,
  "rule_ids": ["RULE-UTL-001"],
  "fundamental": "utility_flash",
  "map": "all",
  "side": "both",
  "level": "intermediario",
  "practical_focus": "Executar pop-flashes rápidos, controlar a potência do arremesso e proteger aliados evitando cegá-los.",
  "when_to_apply": "Quando RULE-UTL-001 apontar flashes cegando aliados ou necessidade de pop-flashes de apoio em entradas.",
  "priority_weight": 95
}
```

## Uso via CLI
```bash
# Diagnóstico completo com recomendações exibidas no terminal
cs2-agent diagnose out.json

# Salvar pacote estrito DiagnoseBundle (diagnostic + recommendations) sem alterar DiagnosticReport 1.0.0
cs2-agent diagnose out.json --with-recommendations -o bundle.json

# Gerar apenas RecommendationReport a partir de um DiagnosticReport, MatchPayload ou .dem
cs2-agent recommend samples/demo1_diag.json
cs2-agent recommend out.json --catalog meu_catalogo.json

# Exportar JSON Schemas estritos do catálogo, recomendações ou bundle
cs2-agent schema --target catalog -o catalog_schema.json
cs2-agent schema --target recommendation -o recommendation_schema.json
cs2-agent schema --target bundle -o bundle_schema.json
```
