package store

import (
	"database/sql"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

func TestTacticsSeedIdempotentAndCoverage(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), DBFileName)
	t.Cleanup(CloseAllDBs)

	first, err := ListTactics(dbPath, "", "", "")
	if err != nil {
		t.Fatalf("erro listando táticas seed: %v", err)
	}
	if len(first) == 0 {
		t.Fatal("esperava seed inicial de táticas")
	}

	// Reabrir o banco não pode duplicar registros
	second, err := ListTactics(dbPath, "", "", "")
	if err != nil {
		t.Fatalf("erro relendo táticas: %v", err)
	}
	if len(second) != len(first) {
		t.Fatalf("seed não foi idempotente: %d vs %d", len(first), len(second))
	}

	// Confirma cobertura mínima nos 5 mapas ativos (CT e TR: Default, Spawn e Execute/Retake)
	requiredMaps := []string{"de_mirage", "de_inferno", "de_dust2", "de_nuke", "de_ancient"}
	for _, mp := range requiredMaps {
		for _, side := range []string{"CT", "TR"} {
			items, err := ListTactics(dbPath, mp, side, "")
			if err != nil {
				t.Fatalf("erro filtrando %s %s: %v", mp, side, err)
			}
			cats := map[string]bool{}
			for _, it := range items {
				cats[it.Category] = true
			}
			if !cats["Default"] {
				t.Errorf("%s %s deveria ter tática Default", mp, side)
			}
			if !cats["Spawn"] {
				t.Errorf("%s %s deveria ter tática Spawn", mp, side)
			}
			if !cats["Execute"] && !cats["Retake"] {
				t.Errorf("%s %s deveria ter tática Execute ou Retake", mp, side)
			}
		}
	}
}

func TestTacticsCRUDAndFilters(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), DBFileName)
	t.Cleanup(CloseAllDBs)

	// Filtro sem resultado deve retornar slice não-nula []
	empty, err := ListTactics(dbPath, "de_inexistente", "CT", "Default")
	if err != nil {
		t.Fatalf("erro inesperado: %v", err)
	}
	if empty == nil || len(empty) != 0 {
		t.Fatalf("esperava slice vazia não-nula, obtido: %#v", empty)
	}

	// Validação de entrada
	if _, err := SaveTactic(dbPath, TacticInput{Map: "de_mirage", Side: "INVALID", Category: "Default", Title: "x", Summary: "y", Positions: "z"}); err == nil {
		t.Fatal("esperava erro para lado inválido")
	}

	// Create
	created, err := SaveTactic(dbPath, TacticInput{
		Map:          "de_anubis",
		Side:         "tr",
		Category:     "execute",
		Title:        "Exec B com fumaça CT",
		Summary:      "Entrada rápida pelo canal com suporte duplo.",
		Positions:    "Canal: 3 · Mid: 2",
		SpawnNotes:   "Vale com spawn próximo ao Canal.",
		UtilityNotes: "Smoke CT + Molotov Pillar",
	})
	if err != nil {
		t.Fatalf("erro criando tática: %v", err)
	}
	if created.ID <= 0 || !created.IsCustom || created.Side != "TR" || created.Category != "Execute" {
		t.Fatalf("tática criada inesperada: %+v", created)
	}

	// Update
	updated, err := SaveTactic(dbPath, TacticInput{
		ID:           created.ID,
		Map:          "de_anubis",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Exec B ajustada",
		Summary:      "Entrada sincronizada pelo Canal.",
		Positions:    "Canal: 4 · Lurker Mid: 1",
		SpawnNotes:   "Apenas se CT jogar recuado.",
		UtilityNotes: "Smoke CT + Flash alta",
	})
	if err != nil {
		t.Fatalf("erro atualizando tática: %v", err)
	}
	if updated.Title != "Exec B ajustada" || updated.CreatedAt != created.CreatedAt || !updated.IsCustom {
		t.Fatalf("tática atualizada inesperada: %+v", updated)
	}

	list, err := ListTactics(dbPath, "de_anubis", "TR", "Execute")
	if err != nil || len(list) != 1 || list[0].ID != created.ID {
		t.Fatalf("filtro pós-update inesperado: %+v (err=%v)", list, err)
	}

	// Delete
	if err := DeleteTactic(dbPath, created.ID); err != nil {
		t.Fatalf("erro excluindo tática: %v", err)
	}
	if err := DeleteTactic(dbPath, created.ID); err == nil {
		t.Fatal("esperava erro ao excluir ID inexistente")
	}
}

func TestOpenAndInitDBConcurrentNoBusy(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), DBFileName)
	t.Cleanup(CloseAllDBs)
	const workers = 12
	start := make(chan struct{})
	errCh := make(chan error, workers*4)

	var wg sync.WaitGroup
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			<-start

			switch idx % 4 {
			case 0:
				st := GetDatabaseStatus(dbPath)
				if st.Error != "" {
					errCh <- errString(st.Error)
				}
			case 1:
				if _, err := GetCoachOverview(dbPath, "", "", "all"); err != nil {
					errCh <- err
				}
			case 2:
				if _, err := GetPreferredPlayer(dbPath); err != nil {
					errCh <- err
				}
			case 3:
				if _, err := ListTactics(dbPath, "", "", ""); err != nil {
					errCh <- err
				}
			}
		}(i)
	}

	close(start)
	wg.Wait()
	close(errCh)

	for err := range errCh {
		t.Fatalf("erro concorrente na inicialização do SQLite: %v", err)
	}

	items, err := ListTactics(dbPath, "", "", "")
	if err != nil {
		t.Fatalf("erro listando táticas após concorrência: %v", err)
	}
	if len(items) != len(defaultTacticsSeed) {
		t.Fatalf("esperava %d táticas seed (sem duplicatas), obtido %d", len(defaultTacticsSeed), len(items))
	}

	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		t.Fatalf("erro reabrindo SQLite: %v", err)
	}
	defer db.Close()

	var journalMode string
	if err := db.QueryRow("PRAGMA journal_mode;").Scan(&journalMode); err != nil {
		t.Fatalf("erro consultando journal_mode: %v", err)
	}
	if !strings.EqualFold(journalMode, "wal") {
		t.Fatalf("esperava journal_mode=wal, obtido %q", journalMode)
	}
}

type errString string

func (e errString) Error() string { return string(e) }

func TestTacticsBoardJSONPersistenceAndMigration(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), DBFileName)
	t.Cleanup(CloseAllDBs)

	// Cria um banco legado sem a coluna board_json e insere uma tática antiga.
	rawDB, err := sql.Open("sqlite", dbPath)
	if err != nil {
		t.Fatalf("erro abrindo sqlite legado: %v", err)
	}
	_, err = rawDB.Exec(`
		CREATE TABLE tactics (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			map TEXT NOT NULL,
			side TEXT NOT NULL,
			category TEXT NOT NULL,
			title TEXT NOT NULL,
			summary TEXT NOT NULL,
			positions TEXT NOT NULL,
			spawn_notes TEXT NOT NULL DEFAULT '',
			utility_notes TEXT NOT NULL DEFAULT '',
			is_custom INTEGER NOT NULL DEFAULT 0,
			created_at TEXT NOT NULL,
			updated_at TEXT NOT NULL
		);
		INSERT INTO tactics (
			map, side, category, title, summary, positions,
			spawn_notes, utility_notes, is_custom, created_at, updated_at
		) VALUES (
			'de_mirage', 'TR', 'Default', 'Tática legada', 'Criada antes do board_json.',
			'A: 1 · Mid: 3 · B: 1', '', '', 1, '2026-12-19T00:00:00Z', '2026-12-19T00:00:00Z'
		);
	`)
	_ = rawDB.Close()
	if err != nil {
		t.Fatalf("erro preparando schema legado: %v", err)
	}

	// Migração automática ao chamar ListTactics não deve quebrar táticas legadas.
	items, err := ListTactics(dbPath, "de_mirage", "TR", "Default")
	if err != nil {
		t.Fatalf("erro listando após migração: %v", err)
	}
	if len(items) != 1 || items[0].Title != "Tática legada" || items[0].BoardJSON != "" {
		t.Fatalf("tática legada inesperada após migração: %+v", items)
	}

	// JSON malformado deve ser rejeitado.
	if _, err := SaveTactic(dbPath, TacticInput{
		Map:       "de_mirage",
		Side:      "TR",
		Category:  "Execute",
		Title:     "Board inválido",
		Summary:   "Teste de validação",
		Positions: "A: 5",
		BoardJSON: "{not-valid-json",
	}); err == nil {
		t.Fatal("esperava erro ao salvar board_json inválido")
	}

	// Persistência de board_json válido.
	boardV1 := `{"version":1,"side":"TR","steps":[{"id":"s1","name":"Spawn / Início","players":[{"id":1,"role":"Entry","x":20,"y":80}],"utilities":[{"id":"u1","kind":"smoke","x":45,"y":30}]}]}`
	created, err := SaveTactic(dbPath, TacticInput{
		Map:       "de_mirage",
		Side:      "TR",
		Category:  "Execute",
		Title:     "Execute A com quadro",
		Summary:   "Execução com keyframes salvos.",
		Positions: "Rampa: 4 · Palácio: 1",
		BoardJSON: boardV1,
	})
	if err != nil {
		t.Fatalf("erro criando tática com board_json: %v", err)
	}
	if created.BoardJSON != boardV1 {
		t.Fatalf("board_json não preservado no create: %q", created.BoardJSON)
	}

	// Atualização do board_json.
	boardV2 := `{"version":1,"side":"TR","steps":[{"id":"s1","name":"Default","players":[{"id":1,"role":"Entry","x":35,"y":65}],"utilities":[]}]}`
	updated, err := SaveTactic(dbPath, TacticInput{
		ID:        created.ID,
		Map:       created.Map,
		Side:      created.Side,
		Category:  created.Category,
		Title:     created.Title,
		Summary:   created.Summary,
		Positions: created.Positions,
		BoardJSON: boardV2,
	})
	if err != nil {
		t.Fatalf("erro atualizando board_json: %v", err)
	}
	if updated.BoardJSON != boardV2 {
		t.Fatalf("board_json não preservado no update: %q", updated.BoardJSON)
	}

	reloaded, err := ListTactics(dbPath, "de_mirage", "TR", "Execute")
	if err != nil || len(reloaded) != 1 || reloaded[0].BoardJSON != boardV2 {
		t.Fatalf("board_json inesperado ao recarregar: %+v (err=%v)", reloaded, err)
	}
}
