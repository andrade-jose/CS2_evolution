package store

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"

	_ "modernc.org/sqlite"
)

const (
	AppDataDirName   = "CS2Evolution"
	DBFileName       = "history.db"
	ParsedFolderName = "parsed"
)


const matchesSchemaSQL = `
CREATE TABLE IF NOT EXISTS matches (
	id INTEGER PRIMARY KEY AUTOINCREMENT,
	demo_sha256 TEXT NOT NULL,
	focus_steamid TEXT NOT NULL,
	ruleset_version TEXT NOT NULL,
	player_name TEXT,
	map TEXT NOT NULL,
	source TEXT NOT NULL,
	rounds_total INTEGER NOT NULL,
	rounds_valid INTEGER NOT NULL,
	rounds_won INTEGER NOT NULL,
	rounds_lost INTEGER NOT NULL,
	kills INTEGER NOT NULL,
	deaths INTEGER NOT NULL,
	assists INTEGER NOT NULL,
	triggered_rules_json TEXT NOT NULL,
	has_auxiliary_signals INTEGER NOT NULL,
	payload_kind TEXT NOT NULL,
	payload_json TEXT NOT NULL,
	ingested_at TEXT NOT NULL,
	UNIQUE(demo_sha256, focus_steamid, ruleset_version)
);
CREATE TABLE IF NOT EXISTS app_settings (
	key TEXT PRIMARY KEY,
	value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tactics (
	id INTEGER PRIMARY KEY AUTOINCREMENT,
	map TEXT NOT NULL,
	side TEXT NOT NULL,
	category TEXT NOT NULL,
	title TEXT NOT NULL,
	summary TEXT NOT NULL,
	positions TEXT NOT NULL,
	spawn_notes TEXT NOT NULL DEFAULT '',
	utility_notes TEXT NOT NULL DEFAULT '',
	board_json TEXT NOT NULL DEFAULT '',
	is_custom INTEGER NOT NULL DEFAULT 0,
	created_at TEXT NOT NULL,
	updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_matches_player_map ON matches(focus_steamid, map);
CREATE INDEX IF NOT EXISTS idx_matches_map_lower ON matches(LOWER(map));
`

const (
	settingPreferredSteamID    = "preferred_focus_steamid"
	settingPreferredPlayerName = "preferred_player_name"
	settingIsIGL               = "is_igl"
)


func isIGLSettingKey(steamID string) string {
	sid := strings.TrimSpace(steamID)
	if sid == "" {
		return settingIsIGL
	}
	return settingIsIGL + ":" + sid
}

func readIsIGL(db *sql.DB, steamID string) bool {
	sid := strings.TrimSpace(steamID)
	if sid != "" {
		var val string
		if err := db.QueryRow("SELECT value FROM app_settings WHERE key = ?", isIGLSettingKey(sid)).Scan(&val); err == nil {
			return strings.EqualFold(strings.TrimSpace(val), "true")
		}
		var prefSID string
		_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredSteamID).Scan(&prefSID)
		if strings.TrimSpace(prefSID) != sid {
			return false
		}
	}
	var fallback string
	if err := db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingIsIGL).Scan(&fallback); err == nil {
		return strings.EqualFold(strings.TrimSpace(fallback), "true")
	}
	return false
}

// ClearMatchHistory apaga registros de partidas do SQLite e arquivos JSON em parsed/.
// Quando keepPreferences é true, preserva intactos tactics e app_settings.
func ClearMatchHistory(dbPath string, keepPreferences bool) (ClearHistoryResult, error) {
	db, dataDir, _, err := getSharedDB(dbPath)
	if err != nil {
		return ClearHistoryResult{}, err
	}

	dbInitMu.Lock()
	defer dbInitMu.Unlock()

	tx, err := db.Begin()
	if err != nil {
		return ClearHistoryResult{}, fmt.Errorf("erro ao iniciar limpeza do histórico: %w", err)
	}
	res, err := tx.Exec("DELETE FROM matches")
	if err != nil {
		_ = tx.Rollback()
		return ClearHistoryResult{}, fmt.Errorf("erro ao limpar partidas do SQLite: %w", err)
	}
	deletedMatches, _ := res.RowsAffected()

	if !keepPreferences {
		if _, err := tx.Exec("DELETE FROM app_settings WHERE key != ?", settingTacticsSeeded); err != nil {
			_ = tx.Rollback()
			return ClearHistoryResult{}, fmt.Errorf("erro ao limpar preferências do jogador: %w", err)
		}
		if _, err := tx.Exec("DELETE FROM tactics WHERE is_custom = 1"); err != nil {
			_ = tx.Rollback()
			return ClearHistoryResult{}, fmt.Errorf("erro ao limpar táticas customizadas: %w", err)
		}
	}

	if err := tx.Commit(); err != nil {
		return ClearHistoryResult{}, fmt.Errorf("erro ao confirmar limpeza do histórico: %w", err)
	}

	deletedJSONs := 0
	parsedDir := filepath.Join(dataDir, ParsedFolderName)
	entries, err := os.ReadDir(parsedDir)
	if err != nil && !os.IsNotExist(err) {
		return ClearHistoryResult{}, fmt.Errorf("erro ao ler pasta parsed/: %w", err)
	}
	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(strings.ToLower(entry.Name()), ".json") {
			continue
		}
		if rmErr := os.Remove(filepath.Join(parsedDir, entry.Name())); rmErr != nil && !os.IsNotExist(rmErr) {
			return ClearHistoryResult{}, fmt.Errorf("erro ao remover JSON '%s': %w", entry.Name(), rmErr)
		}
		deletedJSONs++
	}

	msg := fmt.Sprintf("Histórico limpo: %d registro(s) de partida e %d JSON(s) removidos.", deletedMatches, deletedJSONs)
	if keepPreferences {
		msg += " Táticas e preferências preservadas."
	} else {
		msg += " Preferências e táticas personalizadas também foram removidas."
	}
	return ClearHistoryResult{
		DeletedMatches:  int(deletedMatches),
		DeletedJSONs:    deletedJSONs,
		KeptPreferences: keepPreferences,
		Message:         msg,
	}, nil
}

// GetPreferredPlayer lê o jogador preferido persistido na tabela app_settings.
func GetPreferredPlayer(dbPath string) (PreferredPlayer, error) {
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return PreferredPlayer{}, err
	}

	var pref PreferredPlayer
	_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredSteamID).Scan(&pref.SteamID)
	_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredPlayerName).Scan(&pref.Name)
	pref.SteamID = strings.TrimSpace(pref.SteamID)
	pref.Name = strings.TrimSpace(pref.Name)
	pref.IsIGL = readIsIGL(db, pref.SteamID)
	return pref, nil
}

// GetPlayerRolePrefs lê as preferências manuais de papel (ex.: IGL / Capitão) do jogador informado.
func GetPlayerRolePrefs(dbPath string, steamID string) (PlayerRolePrefs, error) {
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return PlayerRolePrefs{}, err
	}

	sid := strings.TrimSpace(steamID)
	return PlayerRolePrefs{
		SteamID: sid,
		IsIGL:   readIsIGL(db, sid),
	}, nil
}

// SetIsIGL persiste a flag complementar is_igl ("true" | "false") na tabela app_settings.
func SetIsIGL(dbPath string, steamID string, isIGL bool) error {
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return err
	}

	val := "false"
	if isIGL {
		val = "true"
	}
	if _, err := db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingIsIGL, val,
	); err != nil {
		return err
	}
	sid := strings.TrimSpace(steamID)
	if sid != "" {
		if _, err := db.Exec(`
			INSERT INTO app_settings (key, value) VALUES (?, ?)
			ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
			isIGLSettingKey(sid), val,
		); err != nil {
			return err
		}
	}
	return nil
}

// SetPreferredPlayer persiste (ou limpa, quando steamID é vazio) o jogador preferido em app_settings.
func SetPreferredPlayer(dbPath string, steamID string, displayName string) error {
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return err
	}

	sid := strings.TrimSpace(steamID)
	if sid == "" {
		_, err = db.Exec("DELETE FROM app_settings WHERE key IN (?, ?)", settingPreferredSteamID, settingPreferredPlayerName)
		return err
	}
	if _, err := db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingPreferredSteamID, sid,
	); err != nil {
		return err
	}
	name := strings.TrimSpace(displayName)
	if name == "" {
		_, err = db.Exec("DELETE FROM app_settings WHERE key = ?", settingPreferredPlayerName)
		return err
	}
	_, err = db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingPreferredPlayerName, name,
	)
	return err
}

// DefaultDataDir retorna a pasta oficial de dados via os.UserConfigDir() (%APPDATA%\CS2Evolution\ no Windows).
func DefaultDataDir() (string, error) {
	cfgDir, err := os.UserConfigDir()
	if err != nil {
		return "", fmt.Errorf("não foi possível localizar a pasta de configuração do usuário: %w", err)
	}
	return filepath.Join(cfgDir, AppDataDirName), nil
}

// EnsureDataLayout garante que dataDir e dataDir/parsed existam e retorna (dataDir, parsedDir, dbPath).
func EnsureDataLayout(baseDir string) (string, string, string, error) {
	dir := strings.TrimSpace(baseDir)
	if dir == "" {
		var err error
		dir, err = DefaultDataDir()
		if err != nil {
			return "", "", "", err
		}
	}
	dir = absOrRaw(dir)
	parsedDir := filepath.Join(dir, ParsedFolderName)
	if err := os.MkdirAll(parsedDir, 0o755); err != nil {
		return "", "", "", fmt.Errorf("erro ao criar pasta de dados '%s': %w", parsedDir, err)
	}
	return dir, parsedDir, filepath.Join(dir, DBFileName), nil
}

type cachedDB struct {
	db      *sql.DB
	dataDir string
	target  string
}

var (
	dbInitMu sync.Mutex
	dbPoolMu sync.Mutex
	dbPool   = map[string]*cachedDB{}
)

func resolveDBLayout(dbPath string) (string, string, error) {
	if trimmed := strings.TrimSpace(dbPath); trimmed != "" {
		target := absOrRaw(trimmed)
		dataDir := filepath.Dir(target)
		if err := os.MkdirAll(filepath.Join(dataDir, ParsedFolderName), 0o755); err != nil {
			return dataDir, target, fmt.Errorf("erro ao criar pasta de dados '%s': %w", dataDir, err)
		}
		return dataDir, target, nil
	}
	dataDir, _, target, err := EnsureDataLayout("")
	if err != nil {
		return "", "", err
	}
	return dataDir, target, nil
}

// getSharedDB retorna um handle *sql.DB persistente por caminho absoluto,
// inicializando PRAGMAs, schema, migrações e seed apenas uma vez.
func getSharedDB(dbPath string) (*sql.DB, string, string, error) {
	dataDir, target, err := resolveDBLayout(dbPath)
	if err != nil {
		return nil, dataDir, target, err
	}

	dbPoolMu.Lock()
	defer dbPoolMu.Unlock()

	if cached, ok := dbPool[target]; ok && cached != nil && cached.db != nil {
		if _, statErr := os.Stat(target); statErr == nil {
			return cached.db, cached.dataDir, cached.target, nil
		}
		_ = cached.db.Close()
		delete(dbPool, target)
	}

	db, dataDir, target, err := OpenAndInitDB(target)
	if err != nil {
		return nil, dataDir, target, err
	}
	dbPool[target] = &cachedDB{
		db:      db,
		dataDir: dataDir,
		target:  target,
	}
	return db, dataDir, target, nil
}

// CloseDB fecha e remove do pool o handle associado ao caminho informado.
func CloseDB(dbPath string) error {
	trimmed := strings.TrimSpace(dbPath)
	var target string
	if trimmed != "" {
		target = absOrRaw(trimmed)
	} else {
		_, _, defTarget, err := EnsureDataLayout("")
		if err != nil {
			return err
		}
		target = defTarget
	}

	dbPoolMu.Lock()
	cached, ok := dbPool[target]
	if ok {
		delete(dbPool, target)
	}
	dbPoolMu.Unlock()

	if ok && cached != nil && cached.db != nil {
		return cached.db.Close()
	}
	return nil
}

// CloseAllDBs fecha todos os handles *sql.DB persistentes mantidos no pool.
func CloseAllDBs() {
	dbPoolMu.Lock()
	toClose := make([]*sql.DB, 0, len(dbPool))
	for k, cached := range dbPool {
		if cached != nil && cached.db != nil {
			toClose = append(toClose, cached.db)
		}
		delete(dbPool, k)
	}
	dbPoolMu.Unlock()

	for _, db := range toClose {
		_ = db.Close()
	}
}

// OpenAndInitDB abre um handle independente do SQLite oficial (ou caminho explícito em testes)
// criando pastas e tabelas automaticamente. O chamador é responsável por fechar o *sql.DB retornado.
func OpenAndInitDB(dbPath string) (*sql.DB, string, string, error) {
	dataDir, target, err := resolveDBLayout(dbPath)
	if err != nil {
		return nil, dataDir, target, err
	}

	db, err := sql.Open("sqlite", target)
	if err != nil {
		return nil, dataDir, target, fmt.Errorf("falha ao abrir SQLite '%s': %w", target, err)
	}
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)

	if _, err := db.Exec("PRAGMA busy_timeout = 5000;"); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao configurar busy_timeout no SQLite '%s': %w", target, err)
	}

	dbInitMu.Lock()
	defer dbInitMu.Unlock()

	if _, err := db.Exec("PRAGMA journal_mode = WAL;"); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao configurar WAL no SQLite '%s': %w", target, err)
	}
	if _, err := db.Exec(matchesSchemaSQL); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao inicializar esquema SQLite '%s': %w", target, err)
	}
	if err := ensureTacticsBoardColumn(db); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao migrar coluna board_json no SQLite '%s': %w", target, err)
	}
	if err := ensureTacticsSeeded(db); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao popular playbook de táticas '%s': %w", target, err)
	}
	return db, dataDir, target, nil
}

// GetDatabaseStatus inicializa (se necessário) e inspeciona o arquivo history.db oficial.
func GetDatabaseStatus(dbPath string) DatabaseStatus {
	db, dataDir, target, err := getSharedDB(dbPath)
	if err != nil {
		return DatabaseStatus{
			Path:    target,
			DataDir: dataDir,
			Exists:  false,
			Error:   err.Error(),
		}
	}

	var matchesCount int
	var playersCount int
	if err := db.QueryRow("SELECT COUNT(*) FROM matches").Scan(&matchesCount); err != nil {
		return DatabaseStatus{Path: target, DataDir: dataDir, Exists: true, Error: fmt.Sprintf("erro ao consultar matches: %v", err)}
	}
	_ = db.QueryRow("SELECT COUNT(DISTINCT focus_steamid) FROM matches").Scan(&playersCount)
	return DatabaseStatus{
		Path:         target,
		DataDir:      dataDir,
		Exists:       true,
		MatchesCount: matchesCount,
		PlayersCount: playersCount,
	}
}

func fetchRows(db *sql.DB, focusSteamID string, mapName string) ([]rawRow, error) {
	clauses := []string{}
	args := []any{}
	if s := strings.TrimSpace(focusSteamID); s != "" {
		clauses = append(clauses, "focus_steamid = ?")
		args = append(args, s)
	}
	if m := strings.TrimSpace(mapName); m != "" {
		clauses = append(clauses, "map = ?")
		args = append(args, m)
	}
	where := ""
	if len(clauses) > 0 {
		where = "WHERE " + strings.Join(clauses, " AND ") + " "
	}
	query := "SELECT demo_sha256, focus_steamid, ruleset_version, player_name, map, source, " +
		"rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, " +
		"triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json " +
		"FROM matches " + where +
		"ORDER BY map ASC, demo_sha256 ASC, focus_steamid ASC, ruleset_version ASC"

	rows, err := db.Query(query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	var out []rawRow
	for rows.Next() {
		var r rawRow
		if err := rows.Scan(
			&r.DemoSHA256, &r.FocusSteamID, &r.RulesetVersion, &r.PlayerName,
			&r.Map, &r.Source, &r.RoundsTotal, &r.RoundsValid, &r.RoundsWon,
			&r.RoundsLost, &r.Kills, &r.Deaths, &r.Assists,
			&r.TriggeredRulesJSON, &r.HasAuxiliarySignals, &r.PayloadKind, &r.PayloadJSON,
		); err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, rows.Err()
}

func fetchMatchRow(db *sql.DB, demoSHA256 string, focusSteamID string, rulesetVersion string) (*rawRow, error) {
	query := "SELECT demo_sha256, focus_steamid, ruleset_version, player_name, map, source, " +
		"rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, " +
		"triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json " +
		"FROM matches WHERE demo_sha256 = ? AND focus_steamid = ?"
	args := []any{strings.TrimSpace(demoSHA256), strings.TrimSpace(focusSteamID)}
	if rv := strings.TrimSpace(rulesetVersion); rv != "" {
		query += " AND ruleset_version = ?"
		args = append(args, rv)
	}
	query += " ORDER BY ruleset_version ASC LIMIT 1"

	var r rawRow
	err := db.QueryRow(query, args...).Scan(
		&r.DemoSHA256, &r.FocusSteamID, &r.RulesetVersion, &r.PlayerName,
		&r.Map, &r.Source, &r.RoundsTotal, &r.RoundsValid, &r.RoundsWon,
		&r.RoundsLost, &r.Kills, &r.Deaths, &r.Assists,
		&r.TriggeredRulesJSON, &r.HasAuxiliarySignals, &r.PayloadKind, &r.PayloadJSON,
	)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	return &r, nil
}

func fetchPlayerIdentities(db *sql.DB) ([]PlayerIdentity, error) {
	rows, err := db.Query(`
		SELECT focus_steamid, player_name, map
		FROM matches
		ORDER BY focus_steamid ASC, map ASC`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	type acc struct {
		name  string
		count int
		maps  map[string]struct{}
	}
	grouped := map[string]*acc{}
	for rows.Next() {
		var sid, mapName string
		var pName sql.NullString
		if err := rows.Scan(&sid, &pName, &mapName); err != nil {
			return nil, err
		}
		a, ok := grouped[sid]
		if !ok {
			a = &acc{maps: map[string]struct{}{}}
			grouped[sid] = a
		}
		a.count++
		a.maps[mapName] = struct{}{}
		if pName.Valid && strings.TrimSpace(pName.String) != "" && a.name == "" {
			a.name = strings.TrimSpace(pName.String)
		}
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}

	sids := make([]string, 0, len(grouped))
	for sid := range grouped {
		sids = append(sids, sid)
	}
	sort.Strings(sids)

	players := make([]PlayerIdentity, 0, len(sids))
	for _, sid := range sids {
		a := grouped[sid]
		maps := make([]string, 0, len(a.maps))
		for m := range a.maps {
			maps = append(maps, m)
		}
		sort.Strings(maps)
		display := a.name
		if display == "" {
			suffix := sid
			if len(sid) > 6 {
				suffix = sid[len(sid)-6:]
			}
			display = "Jogador " + suffix
		}
		players = append(players, PlayerIdentity{
			SteamID:      sid,
			DisplayName:  display,
			MatchesCount: a.count,
			Maps:         maps,
		})
	}
	return players, nil
}

func decodePayload(r rawRow) (rawDiagnostic, *rawBundle, error) {
	if r.PayloadKind == "diagnose_bundle" {
		var b rawBundle
		if err := json.Unmarshal([]byte(r.PayloadJSON), &b); err != nil {
			return rawDiagnostic{}, nil, fmt.Errorf("payload_json corrompido (demo %s, jogador %s): %w", r.DemoSHA256, r.FocusSteamID, err)
		}
		return b.Diagnostic, &b, nil
	}
	var d rawDiagnostic
	if err := json.Unmarshal([]byte(r.PayloadJSON), &d); err != nil {
		return rawDiagnostic{}, nil, fmt.Errorf("payload_json corrompido (demo %s, jogador %s): %w", r.DemoSHA256, r.FocusSteamID, err)
	}
	return d, nil, nil
}

func parseRules(raw string) []string {
	var list []string
	if err := json.Unmarshal([]byte(raw), &list); err != nil {
		return []string{}
	}
	return list
}
