import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from cs2_agent import cli, web
from cs2_agent.storage import LocalMatchStore
from cs2_agent.summary import summarize_diagnostics
from cs2_agent.web import WebDashboardServer, create_web_server, handle_api_request

from test_summary import FOCUS_SID, _make_enriched_bundle

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _request(url: str, method: str = "GET"):
    req = urllib.request.Request(url, method=method, data=b"{}" if method in ("POST", "PUT", "PATCH") else None)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "web.db"
    bundle_a = _make_enriched_bundle(sha=SHA_A, map_name="de_cache")
    bundle_b = _make_enriched_bundle(sha=SHA_B, map_name="de_nuke")
    bare_c = _make_enriched_bundle(sha=SHA_C, map_name="de_mirage").diagnostic
    alt_ruleset_a = bundle_a.diagnostic.model_copy(
        update={"meta": bundle_a.diagnostic.meta.model_copy(update={"ruleset_version": "9.9.9"})}
    )
    with LocalMatchStore(path) as store:
        store.ingest(bundle_a, player_name="mono_kawai")
        store.ingest(bundle_b)
        store.ingest(bare_c)
        store.ingest(alt_ruleset_a)
    return path


@pytest.fixture()
def base_url(db_path: Path):
    server = create_web_server(db_path, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.url.rstrip("/")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_index_is_self_contained_and_offline(base_url: str) -> None:
    for path in ("/", "/index.html"):
        status, headers, body = _request(base_url + path)
        assert status == 200
        assert headers["Content-Type"].startswith("text/html")
        assert "default-src 'none'" in headers["Content-Security-Policy"]
        html = body.decode("utf-8")
        assert "CS2 Evolution" in html
        assert "/api/summary" in html and "/api/matches" in html
        assert "createElementNS" in html
        assert "nav-overview" in html and "nav-matches" in html
        assert "f-player" in html and "f-map" in html
        assert "Foco do Treino" in html
        assert "Entenda as métricas" in html
        assert '<details class="glossary-box" id="glossary-panel">' in html
        assert "tabindex" in html
        assert "Resumo & Recomendações" in html
        assert "RULE_REF_RATE" in html
        assert "value: x.pooled_raw_rate" in html
        assert "warn-focus-banner" in html
        assert "hotspot-grid" in html
        assert "statusColor(" in html
        sanitized = html.replace("http://www.w3.org/2000/svg", "")
        for forbidden in ("http://", "https://", "//cdn", "<script src", "<link", "@import", "innerHTML", "googleapis"):
            assert forbidden not in sanitized, forbidden


def test_api_matches_with_and_without_filters(base_url: str) -> None:
    status, headers, body = _request(base_url + "/api/matches")
    assert status == 200 and headers["Content-Type"].startswith("application/json")
    records = json.loads(body)
    assert [r["map"] for r in records] == ["de_cache", "de_cache", "de_mirage", "de_nuke"]
    assert "payload_json" not in records[0]
    named = [r for r in records if r["player_name"] == "mono_kawai"]
    assert len(named) == 1 or len(named) == 2

    _, _, body = _request(base_url + "/api/matches?map=de_nuke")
    assert [r["map"] for r in json.loads(body)] == ["de_nuke"]
    _, _, body = _request(base_url + f"/api/matches?focus_steamid={FOCUS_SID}&ruleset_version=9.9.9")
    assert [r["ruleset_version"] for r in json.loads(body)] == ["9.9.9"]
    _, _, body = _request(base_url + "/api/matches?focus_steamid=000")
    assert json.loads(body) == []


def test_api_match_detail_and_ruleset_handling(base_url: str) -> None:
    # Duas versões de ruleset para a partida A: exige ?ruleset_version=
    status, _, body = _request(f"{base_url}/api/matches/{SHA_A}/{FOCUS_SID}")
    assert status == 400
    assert "ruleset_version" in json.loads(body)["error"]

    status, _, body = _request(f"{base_url}/api/matches/{SHA_A}/{FOCUS_SID}?ruleset_version=0.1.0")
    assert status == 200
    bundle = json.loads(body)
    assert bundle["bundle_schema_version"] == "1.0.0"
    assert bundle["diagnostic"]["meta"]["demo_sha256"] == SHA_A
    assert bundle["insights"] is not None

    status, _, body = _request(f"{base_url}/api/matches/{SHA_A}/{FOCUS_SID}?ruleset_version=9.9.9")
    assert status == 200
    assert json.loads(body)["diagnostic_schema_version"] == "1.0.0"

    # Partida com um único ruleset e payload DiagnosticReport simples
    status, _, body = _request(f"{base_url}/api/matches/{SHA_C}/{FOCUS_SID}")
    assert status == 200
    assert json.loads(body)["meta"]["demo_sha256"] == SHA_C


def test_api_summary_matches_backend_and_is_deterministic(base_url: str, db_path: Path) -> None:
    status, _, body1 = _request(base_url + "/api/summary")
    assert status == 200
    parsed = json.loads(body1)
    assert parsed["summary_schema_version"] == "1.0.0"
    assert parsed["totals"]["matches_total"] == 3
    assert parsed["auxiliary_signals"] is not None

    with LocalMatchStore(db_path, create=False) as store:
        expected = summarize_diagnostics(store.load_reports_for_summary()).model_dump(mode="json")
    assert parsed == expected

    _, _, body2 = _request(base_url + "/api/summary")
    assert body1 == body2

    _, _, body = _request(base_url + "/api/summary?map=de_nuke&recurrence_min_matches=1")
    filtered = json.loads(body)
    assert filtered["totals"]["matches_total"] == 1
    assert filtered["meta"]["recurrence_min_matches"] == 1


def test_api_errors_400_404_405(base_url: str) -> None:
    assert _request(base_url + "/api/summary?recurrence_min_matches=abc")[0] == 400
    assert _request(base_url + "/api/summary?recurrence_min_matches=0")[0] == 400
    status, _, body = _request(base_url + "/api/summary?map=de_vertigo")
    assert status == 404 and "error" in json.loads(body)

    assert _request(base_url + f"/api/matches/nao-e-sha/{FOCUS_SID}")[0] == 400
    assert _request(f"{base_url}/api/matches/{'d' * 64}/{FOCUS_SID}")[0] == 404
    assert _request(f"{base_url}/api/matches/{SHA_C}/{FOCUS_SID}/extra")[0] == 404
    assert _request(base_url + "/api/nope")[0] == 404
    assert _request(base_url + "/nope")[0] == 404

    for method in ("POST", "PUT", "DELETE", "PATCH"):
        status, headers, body = _request(base_url + "/api/matches", method=method)
        assert status == 405, method
        assert headers["Allow"] == "GET"
        assert "error" in json.loads(body)


def test_create_server_validates_db_and_port(tmp_path: Path, db_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        create_web_server(tmp_path / "inexistente.db", port=0)
    with pytest.raises(ValueError):
        create_web_server(db_path, port=70000)
    server = create_web_server(db_path, port=0)
    try:
        assert isinstance(server, WebDashboardServer)
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()
    assert web.DEFAULT_WEB_PORT == 8765 and web.DEFAULT_WEB_HOST == "127.0.0.1"
    assert handle_api_request(db_path, "/api/matches", {})[0] == 200


def test_cli_web_missing_db_and_no_open(tmp_path: Path, db_path: Path, monkeypatch, capsys) -> None:
    assert cli.main(["web", "--db", str(tmp_path / "nada.db"), "--port", "0", "--no-open"]) == 1
    assert "Banco local não encontrado" in capsys.readouterr().err

    def _interrupt(self, *args, **kwargs):
        raise KeyboardInterrupt

    opened: list[str] = []
    monkeypatch.setattr(WebDashboardServer, "serve_forever", _interrupt)
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, *a, **k: opened.append(url) or True)

    assert cli.main(["web", "--db", str(db_path), "--port", "0", "--no-open"]) == 0
    out = capsys.readouterr().out
    assert "Interface web local em http://127.0.0.1:" in out
    assert opened == []

    assert cli.main(["web", "--db", str(db_path), "--port", "0"]) == 0
    capsys.readouterr()
    assert len(opened) == 1 and opened[0].startswith("http://127.0.0.1:")
