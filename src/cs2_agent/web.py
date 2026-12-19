"""Interface web local, somente leitura e offline, sobre o histórico SQLite (LocalMatchStore)."""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from cs2_agent.storage import DEFAULT_DB_PATH, LocalMatchStore
from cs2_agent.summary import summarize_diagnostics

DEFAULT_WEB_HOST = "127.0.0.1"
DEFAULT_WEB_PORT = 8765

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_HTML_CSP = (
    "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
)


def _first_param(query: dict[str, list[str]], name: str) -> str | None:
    values = query.get(name)
    if not values:
        return None
    cleaned = values[0].strip()
    return cleaned or None


def handle_api_request(
    db_path: Path | None, path: str, query: dict[str, list[str]]
) -> tuple[int, Any]:
    """Resolve uma rota GET /api/... e retorna (status HTTP, objeto JSON-serializável)."""
    focus_steamid = _first_param(query, "focus_steamid")
    map_name = _first_param(query, "map")
    ruleset_version = _first_param(query, "ruleset_version")

    if path == "/api/matches":
        with LocalMatchStore(db_path, create=False) as store:
            records = store.list_matches(
                focus_steamid=focus_steamid, map_name=map_name, ruleset_version=ruleset_version
            )
        return 200, [r.model_dump(mode="json") for r in records]

    if path == "/api/summary":
        raw_min = _first_param(query, "recurrence_min_matches")
        min_matches = 2
        if raw_min is not None:
            try:
                min_matches = int(raw_min)
            except ValueError:
                return 400, {"error": "recurrence_min_matches deve ser um inteiro >= 1."}
            if min_matches < 1:
                return 400, {"error": "recurrence_min_matches deve ser um inteiro >= 1."}
        with LocalMatchStore(db_path, create=False) as store:
            items = store.load_reports_for_summary(
                focus_steamid=focus_steamid, map_name=map_name, ruleset_version=ruleset_version
            )
        if not items:
            return 404, {"error": "Nenhuma partida armazenada para os filtros informados."}
        summary = summarize_diagnostics(items, recurrence_min_matches=min_matches)
        return 200, summary.model_dump(mode="json")

    prefix = "/api/matches/"
    if path.startswith(prefix):
        parts = path[len(prefix):].split("/")
        if len(parts) != 2:
            return 404, {"error": f"Rota não encontrada: {path}"}
        sha, sid = parts[0].strip(), parts[1].strip()
        if not _SHA256_RE.match(sha):
            return 400, {"error": "demo_sha256 deve conter 64 caracteres hexadecimais minúsculos."}
        if not sid:
            return 400, {"error": "focus_steamid não pode ser vazio."}
        with LocalMatchStore(db_path, create=False) as store:
            found = store.find_payloads(sha, sid, ruleset_version=ruleset_version)
        if not found:
            return 404, {"error": "Partida não encontrada para os parâmetros informados."}
        if len(found) > 1:
            versions = ", ".join(v for v, _ in found)
            return 400, {
                "error": "Há mais de um ruleset_version para esta partida; "
                f"informe ?ruleset_version=<versão> (disponíveis: {versions})."
            }
        return 200, found[0][1].model_dump(mode="json")

    return 404, {"error": f"Rota não encontrada: {path}"}


def _json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class _DashboardHandler(BaseHTTPRequestHandler):
    server_version = "cs2-agent-web"
    protocol_version = "HTTP/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str,
        *,
        extra_headers: dict[str, str] | None = None,
        send_body: bool = True,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def _send_json(self, status: int, obj: Any, *, extra_headers: dict[str, str] | None = None) -> None:
        self._send(status, _json_bytes(obj), "application/json; charset=utf-8", extra_headers=extra_headers)

    def do_GET(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        path = unquote(parts.path)
        query = parse_qs(parts.query, keep_blank_values=False)

        if path in ("/", "/index.html"):
            self._send(
                200,
                INDEX_HTML.encode("utf-8"),
                "text/html; charset=utf-8",
                extra_headers={"Content-Security-Policy": _HTML_CSP},
            )
            return

        if path.startswith("/api/"):
            try:
                status, obj = handle_api_request(self.server.db_path, path, query)  # type: ignore[attr-defined]
            except FileNotFoundError as exc:
                status, obj = 500, {"error": str(exc)}
            except ValueError as exc:
                status, obj = 400, {"error": str(exc)}
            except Exception as exc:  # noqa: BLE001
                status, obj = 500, {"error": f"Erro interno: {exc}"}
            self._send_json(status, obj)
            return

        self._send_json(404, {"error": f"Rota não encontrada: {path}"})

    def _method_not_allowed(self) -> None:
        self._send_json(
            405,
            {"error": "Método não permitido; esta interface é somente leitura (GET)."},
            extra_headers={"Allow": "GET"},
        )

    do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _method_not_allowed  # type: ignore[assignment]


class WebDashboardServer(ThreadingHTTPServer):
    """Servidor HTTP local somente leitura sobre o histórico SQLite."""

    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, server_address: tuple[str, int], db_path: Path) -> None:
        self.db_path = db_path
        super().__init__(server_address, _DashboardHandler)

    @property
    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}/"


def create_web_server(
    db_path: str | Path | None = None,
    *,
    host: str = DEFAULT_WEB_HOST,
    port: int = DEFAULT_WEB_PORT,
) -> WebDashboardServer:
    """Valida o banco SQLite e cria (sem iniciar) o servidor local."""
    if not 0 <= int(port) <= 65535:
        raise ValueError(f"Porta inválida: {port} (use 0-65535).")
    resolved = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    with LocalMatchStore(resolved, create=False):
        pass
    return WebDashboardServer((host, int(port)), resolved)


INDEX_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CS2 Evolution — Dashboard Local</title>
<style>
:root{
  --bg:#0b0e14;--side:#0f141e;--panel:#141a26;--panel2:#1a2232;--line:#252f44;
  --text:#e6ebf4;--muted:#8893a8;--ct:#4da3ff;--tr:#f0a44b;--ok:#3ec982;
  --warn:#e8b84b;--bad:#f06565;--flash:#5cc8ff;--smoke:#9aa7b8;--moly:#f59f45;--he:#ef6a6a;
  --radius:12px;--radius-sm:8px;
}
*{box-sizing:border-box}
html{min-height:100%}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;display:flex;align-items:flex-start;min-height:100vh}
/* Sidebar */
.sidebar{width:252px;flex-shrink:0;background:var(--side);border-right:1px solid var(--line);padding:20px 16px;display:flex;flex-direction:column;gap:20px;position:sticky;top:0;align-self:start;min-height:100vh;max-height:100vh;overflow-y:auto}
.brand{display:flex;align-items:center;gap:10px;padding:4px 4px 12px;border-bottom:1px solid var(--line)}
.brand-mark{width:34px;height:34px;border-radius:9px;background:var(--panel2);border:1px solid var(--line);display:grid;place-items:center;flex-shrink:0}
.brand h1{font-size:15px;margin:0;letter-spacing:.01em;font-weight:700}
.brand span{display:block;font-size:11px;color:var(--muted)}
.nav-group{display:flex;flex-direction:column;gap:4px}
.nav-label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;padding:0 8px 4px;font-weight:600}
.nav-btn{width:100%;text-align:left;background:transparent;border:1px solid transparent;color:var(--muted);border-radius:var(--radius-sm);padding:8px 10px;font:inherit;cursor:pointer;display:flex;align-items:center;justify-content:space-between;transition:background .15s,color .15s,border-color .15s}
.nav-btn:hover{background:var(--panel);color:var(--text)}
.nav-btn.active{background:var(--panel2);border-color:var(--line);color:var(--text);font-weight:600}
.count-pill{font-size:11px;padding:1px 7px;border-radius:999px;background:var(--panel);border:1px solid var(--line);color:var(--muted)}
.nav-btn.active .count-pill{color:var(--ct);border-color:rgba(77,163,255,.4)}
.filter-group{display:flex;flex-direction:column;gap:10px}
.field label{display:block;font-size:11px;color:var(--muted);margin-bottom:4px;text-transform:uppercase;letter-spacing:.04em}
select,button.ctrl{width:100%;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:var(--radius-sm);padding:7px 10px;font:inherit;font-size:13px}
select:focus,button:focus-visible{outline:2px solid rgba(77,163,255,.45);outline-offset:1px}
button.ctrl{cursor:pointer;color:var(--muted);transition:border-color .15s,color .15s}
button.ctrl:hover{border-color:var(--ct);color:var(--text)}
.side-foot{margin-top:auto;padding-top:12px;border-top:1px solid var(--line);font-size:11px;color:var(--muted);line-height:1.45}
.dot-ok{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--ok);margin-right:6px;vertical-align:middle}
/* Main layout */
.workspace{flex:1;min-width:0;padding:22px 26px 56px}
.container{max-width:1280px;margin:0 auto}
.page-head{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:18px}
.page-title{font-size:22px;margin:0;font-weight:700;letter-spacing:-.01em}
.page-sub{font-size:13px;color:var(--muted);margin:4px 0 0}
.section-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:24px 0 10px}
.section-title{font-size:14px;margin:0;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:600}
/* Grids & Cards */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px}
.grid-2{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
.grid-3{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px;min-width:0}
.card.hover{cursor:pointer;transition:border-color .15s,background .15s,transform .12s}
.card.hover:hover{border-color:var(--ct);background:var(--panel2);transform:translateY(-1px)}
.card-title{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin:0 0 8px;display:flex;align-items:center;justify-content:space-between;gap:8px;font-weight:600}
.kpi-value{font-size:26px;font-weight:700;line-height:1.15;letter-spacing:-.02em}
.kpi-sub{font-size:12px;color:var(--muted);margin-top:4px}
.kpi-donut{display:flex;align-items:center;gap:12px}
.kpi-donut .kpi-value{font-size:22px}
/* Badges & Chips */
.tag{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;border:1px solid var(--line);white-space:nowrap;letter-spacing:.02em}
.tag.ok{color:var(--ok);border-color:rgba(62,201,130,.45);background:rgba(62,201,130,.08)}
.tag.notable,.tag.triggered,.tag.high{color:var(--bad);border-color:rgba(240,101,101,.45);background:rgba(240,101,101,.09)}
.tag.medium{color:var(--warn);border-color:rgba(232,184,75,.45);background:rgba(232,184,75,.08)}
.tag.low,.tag.ct{color:var(--ct);border-color:rgba(77,163,255,.45);background:rgba(77,163,255,.08)}
.tag.tr{color:var(--tr);border-color:rgba(240,164,75,.45);background:rgba(240,164,75,.08)}
.tag.insufficient_data,.tag.muted-tag{color:var(--muted);background:rgba(136,147,168,.08)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);font-family:ui-monospace,Consolas,monospace;font-size:11px;color:var(--text)}
.chip .chip-ctx{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--muted);font-size:11px}
.chip.rule{font-family:ui-monospace,Consolas,monospace;color:var(--bad);border-color:rgba(240,101,101,.35);background:rgba(240,101,101,.08)}
.chip.clean{font-family:system-ui,sans-serif;color:var(--ok);border-color:rgba(62,201,130,.35);background:rgba(62,201,130,.08)}
/* Match Card */
.match-card-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;margin-bottom:8px}
.match-map{font-size:16px;font-weight:700}
.match-player{font-size:12px;color:var(--muted)}
.match-score{display:flex;align-items:baseline;justify-content:space-between;gap:10px;padding:8px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);margin:8px 0}
.match-score .big{font-size:20px;font-weight:700}
.match-stats{display:flex;gap:14px;font-size:12px;color:var(--muted)}
.match-stats strong{color:var(--text)}
/* Bottleneck Card */
.bn-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}
.bn-rank{font-size:11px;font-weight:700;padding:2px 7px;border-radius:6px;background:rgba(240,101,101,.14);color:var(--bad);border:1px solid rgba(240,101,101,.35)}
.bn-title{font-size:15px;font-weight:600;margin:0 0 6px}
.bn-meta{display:flex;flex-wrap:wrap;gap:10px;font-size:12px;color:var(--muted);margin-top:8px}
/* Tabs */
.tabs{display:flex;flex-wrap:wrap;gap:6px;padding:6px;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);margin:14px 0 16px}
.tab-btn{background:transparent;border:1px solid transparent;color:var(--muted);border-radius:var(--radius-sm);padding:7px 12px;font:inherit;font-size:13px;cursor:pointer;font-weight:500}
.tab-btn:hover{color:var(--text);background:var(--panel2)}
.tab-btn.active{background:var(--panel2);border-color:rgba(77,163,255,.5);color:var(--ct);font-weight:600}
.back-btn{background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:var(--radius-sm);padding:6px 12px;font:inherit;font-size:13px;cursor:pointer;margin-bottom:12px;display:inline-flex;align-items:center;gap:6px}
.back-btn:hover{border-color:var(--ct);color:var(--ct)}
/* Charts */
.chart-box{width:100%;display:block}
.svg-block{width:100%;height:auto;display:block}
.legend{display:flex;flex-wrap:wrap;gap:10px;font-size:11px;color:var(--muted);margin-top:8px}
.legend-item{display:inline-flex;align-items:center;gap:5px}
.swatch{width:9px;height:9px;border-radius:3px;display:inline-block}
.rule-row{padding:10px 0;border-bottom:1px solid var(--line)}
.rule-row:last-child{border-bottom:none;padding-bottom:0}
.rule-row-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px}
.rule-id{font-family:ui-monospace,Consolas,monospace;font-size:12px;font-weight:700}
.muted{color:var(--muted)}
.small{font-size:12px}
.kv-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-top:8px}
.kv{background:var(--panel2);border:1px solid var(--line);border-radius:var(--radius-sm);padding:8px 10px}
.kv .k{font-size:11px;color:var(--muted)}
.kv .v{font-size:14px;font-weight:600;margin-top:2px;word-break:break-word}
.list-clean{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.list-item{background:var(--panel2);border:1px solid var(--line);border-radius:var(--radius-sm);padding:10px 12px}
.note-list{margin:4px 0 0;padding-left:18px;color:var(--muted);font-size:12px}
a.rec-link{color:var(--ct);font-weight:600;text-decoration:none}
a.rec-link:hover{text-decoration:underline}
.error-box{background:rgba(240,101,101,.08);border:1px solid rgba(240,101,101,.4);border-radius:var(--radius);padding:14px 16px;color:var(--bad)}
.empty-box{background:var(--panel);border:1px dashed var(--line);border-radius:var(--radius);padding:20px;color:var(--muted);text-align:center}
/* UX para iniciantes: glossário, tooltips, banner de foco e avisos */
.sigla{font-family:ui-monospace,Consolas,monospace;font-size:10px;color:var(--muted);letter-spacing:.03em;padding:1px 6px;border-radius:5px;background:var(--panel2);border:1px solid var(--line);font-weight:600;text-transform:none}
.title-stack{display:flex;flex-direction:column;gap:2px}
.title-stack .sub-code{font-family:ui-monospace,Consolas,monospace;font-size:10px;color:var(--muted);font-weight:600;letter-spacing:.03em;text-transform:none}
.tip{position:relative;display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;border:1px solid var(--line);background:var(--panel2);color:var(--muted);font-size:10px;font-weight:700;cursor:help;margin-left:5px;vertical-align:middle;line-height:1;flex-shrink:0}
.tip:hover,.tip:focus-visible{color:var(--ct);border-color:var(--ct);outline:none}
.tip .tip-pop{visibility:hidden;opacity:0;pointer-events:none;position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%);width:240px;background:#090d14;color:var(--text);border:1px solid var(--ct);border-radius:8px;padding:8px 10px;font-size:12px;font-weight:400;line-height:1.4;text-transform:none;letter-spacing:0;z-index:30;box-shadow:0 8px 24px rgba(0,0,0,.45);transition:opacity .12s;text-align:left}
.tip:hover .tip-pop,.tip:focus-visible .tip-pop{visibility:visible;opacity:1}
.glossary-box{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius-sm);padding:8px 10px}
.glossary-box summary{cursor:pointer;font-size:12px;font-weight:600;color:var(--text);list-style:none;display:flex;align-items:center;justify-content:space-between}
.glossary-box summary::-webkit-details-marker{display:none}
.glossary-box summary::after{content:"+";color:var(--muted);font-weight:700}
.glossary-box[open] summary::after{content:"−"}
.glossary-list{margin:8px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:7px;font-size:11px;line-height:1.4;color:var(--muted)}
.glossary-list strong{color:var(--text);font-family:ui-monospace,Consolas,monospace;font-size:10.5px}
.focus-banner{background:linear-gradient(135deg,rgba(240,101,101,.12),rgba(20,26,38,.98) 58%);border:1px solid rgba(240,101,101,.42);border-radius:var(--radius);padding:16px 18px;margin-bottom:16px;display:flex;flex-wrap:wrap;gap:14px;align-items:center;justify-content:space-between}
.focus-banner.ok-banner{background:linear-gradient(135deg,rgba(62,201,130,.12),rgba(20,26,38,.98) 58%);border-color:rgba(62,201,130,.4)}
.focus-banner.muted-banner{background:linear-gradient(135deg,rgba(136,147,168,.12),rgba(20,26,38,.98) 58%);border-color:var(--line)}
.focus-banner-body{flex:1;min-width:240px}
.focus-eyebrow{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--bad);margin-bottom:4px}
.focus-banner.ok-banner .focus-eyebrow{color:var(--ok)}
.focus-banner.muted-banner .focus-eyebrow{color:var(--muted)}
.focus-banner h3{font-size:18px;margin:0 0 4px;line-height:1.25}
.focus-banner p{font-size:13px;color:var(--text);opacity:.9;margin:0}
.cta-group{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.btn-primary{background:var(--ct);color:#08101c;border:1px solid var(--ct);border-radius:var(--radius-sm);padding:8px 14px;font:inherit;font-size:13px;font-weight:700;cursor:pointer}
.btn-primary:hover{filter:brightness(1.08)}
.btn-secondary{background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:var(--radius-sm);padding:8px 12px;font:inherit;font-size:13px;font-weight:600;cursor:pointer}
.btn-secondary:hover{border-color:var(--ct);color:var(--ct)}
.warn-banner{background:rgba(232,184,75,.1);border:1px solid rgba(232,184,75,.45);border-radius:var(--radius);padding:12px 14px;margin-bottom:14px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.warn-banner strong{color:var(--warn)}
.player-shortcut{background:var(--panel2);border:1px solid rgba(232,184,75,.45);color:var(--text);border-radius:999px;padding:4px 10px;font:inherit;font-size:12px;cursor:pointer}
.player-shortcut:hover{border-color:var(--warn);color:var(--warn)}
.empty-actions{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin-top:12px}
.code-pill{display:inline-block;margin-top:6px;padding:4px 10px;border-radius:6px;background:#090d14;border:1px solid var(--line);font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--ct)}
.question-head{font-size:16px;font-weight:700;margin:26px 0 10px;color:var(--text);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}
.question-head small{font-size:12px;font-weight:400;color:var(--muted)}
.summary-hero-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.grid-2 > .card:last-child:nth-child(odd){grid-column:1 / -1}
.hotspot-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px}
.focus-banner.warn-focus-banner{background:linear-gradient(135deg,rgba(232,184,75,.14),rgba(20,26,38,.98) 58%);border-color:rgba(232,184,75,.48)}
.focus-banner.warn-focus-banner .focus-eyebrow{color:var(--warn)}
@media (max-width:900px){
  body{flex-direction:column;align-items:stretch}
  .sidebar{width:100%;min-height:auto;max-height:none;height:auto;position:static;align-self:stretch;overflow-y:visible;border-right:none;border-bottom:1px solid var(--line);padding:14px 16px;gap:12px}
  .nav-group{flex-direction:row;flex-wrap:wrap;align-items:center}
  .nav-group .nav-label{width:100%}
  .nav-btn{width:auto;flex:1;min-width:140px}
  .filter-group{flex-direction:row;flex-wrap:wrap;align-items:flex-end}
  .filter-group .nav-label{width:100%}
  .field{flex:1;min-width:150px}
  button.ctrl{width:auto;min-width:130px}
  .glossary-box{width:100%}
  .side-foot{margin-top:0;padding-top:8px;display:flex;flex-wrap:wrap;gap:6px 12px;justify-content:space-between}
  .workspace{padding:16px}
}
</style>
</head>
<body>
<aside class="sidebar">
  <div class="brand">
    <div class="brand-mark" id="brand-icon" aria-hidden="true"></div>
    <div>
      <h1>CS2 Evolution</h1>
      <span>Dashboard local</span>
    </div>
  </div>
  <nav class="nav-group" aria-label="Navegação principal">
    <div class="nav-label">Painel</div>
    <button id="nav-overview" class="nav-btn active" type="button">
      <span>Visão Geral</span>
    </button>
    <button id="nav-matches" class="nav-btn" type="button">
      <span>Partidas</span>
      <span id="nav-matches-count" class="count-pill">0</span>
    </button>
  </nav>
  <div class="filter-group">
    <div class="nav-label">Filtros</div>
    <div class="field">
      <label for="f-player">Jogador</label>
      <select id="f-player"></select>
    </div>
    <div class="field">
      <label for="f-map">Mapa</label>
      <select id="f-map"></select>
    </div>
    <button id="btn-clear" class="ctrl" type="button">Limpar filtros</button>
  </div>
  <details class="glossary-box" id="glossary-panel">
    <summary>Entenda as métricas</summary>
    <ul id="glossary-list" class="glossary-list"></ul>
  </details>
  <div class="side-foot">
    <div><span class="dot-ok"></span>Modo offline · somente leitura</div>
    <div class="muted">Sem CDN externo · SQLite local</div>
  </div>
</aside>
<main class="workspace">
  <div id="app" class="container"><p class="muted">Carregando dados locais…</p></div>
</main>
<script>
"use strict";
const SVG_NS = "http://www.w3.org/2000/svg";
const app = document.getElementById("app");
const state = { matches: [], player: "", map: "", view: "overview" };
const STATUS = {
  notable: "▲ Atenção", ok: "✓ OK", insufficient_data: "○ Amostra baixa",
  triggered: "● Prioridade", partial: "▲ Parcial", missing_key: "○ Sem chave",
  private_profile: "○ Privado", unavailable: "○ Indisponível",
  low: "● Prioridade baixa", medium: "▲ Atenção média", high: "● Prioridade alta"
};
const STATUS_CLASS = {
  notable: "notable", ok: "ok", insufficient_data: "insufficient_data",
  triggered: "triggered", partial: "medium", missing_key: "insufficient_data",
  private_profile: "insufficient_data", unavailable: "insufficient_data",
  low: "low", medium: "medium", high: "high"
};
const RULE_INFO = {
  "RULE-MOV-001": { name: "Parada antes de atirar", action: "Pare completamente (tecla oposta) antes do primeiro tiro de rifle para manter a precisão." },
  "RULE-TRD-001": { name: "Mortes isoladas (sem troca)", action: "Avance próximo de um aliado para que ele consiga eliminar quem te abater." },
  "RULE-OPN-001": { name: "Duelos de abertura", action: "Evite abrir sozinho sem utilitária; combine flash ou vantagem numérica no início do round." },
  "RULE-UTL-001": { name: "Flashes cegando aliados", action: "Avise o time antes de lançar ou use flashes curtas atrás da linha de avanço." },
  "RULE-ECO-001": { name: "Disciplina econômica", action: "Combine a compra com a equipe para não gastar sozinho em rounds de economia." }
};
const GLOSSARY = {
  "ADR": "Média de dano real causado aos inimigos por round válido (quanto maior, mais impacto).",
  "OpDiff": "Diferença entre aberturas vencidas e perdidas no primeiro duelo do round.",
  "IC95%": "Faixa provável onde a taxa real fica com 95% de confiança; evita decisões no chute.",
  "Taxa ajustada": "Taxa suavizada quando há poucos lances, reduzindo exageros de amostra pequena.",
  "HS%": "Percentual de acertos direcionados ou abates que atingiram a cabeça.",
  "Force buy": "Compra forçada com pouco dinheiro, mesmo sem kit completo de rifle e utilitárias.",
  "Full buy": "Compra completa da equipe com rifles principais, colete e utilitárias."
};
const ECON_LABELS = { pistol: "Pistol", eco: "Eco (economia)", force: "Force buy", full_buy: "Full buy", anti_eco: "Anti-eco" };
const HIT_LABELS = { head: "Cabeça", chest: "Peito", stomach: "Estômago", arms: "Braços", legs: "Pernas", other: "Outros" };
const RULE_REF_RATE = {
  "RULE-MOV-001": 0.22,
  "RULE-TRD-001": 0.55,
  "RULE-OPN-001": 0.50,
  "RULE-UTL-001": 0.12,
  "RULE-ECO-001": 0.25
};
const ruleLabel = (rid) => (RULE_INFO[rid] && RULE_INFO[rid].name) || rid;
const ruleAction = (rid) => (RULE_INFO[rid] && RULE_INFO[rid].action) || "Revise os lances destacados nesta regra e pratique o fundamento nas próximas partidas.";
const ruleRef = (rid) => (RULE_REF_RATE[rid] !== undefined ? RULE_REF_RATE[rid] : null);
const statusColor = (st) => (st === "notable" || st === "triggered" || st === "high") ? COLORS.bad : (st === "ok" ? COLORS.ok : (st === "partial" || st === "medium" ? COLORS.warn : COLORS.muted));
const COLORS = {
  ct: "#4da3ff", tr: "#f0a44b", ok: "#3ec982", warn: "#e8b84b", bad: "#f06565",
  muted: "#5f6b82", track: "#1e2636", line: "#2b364c",
  flash: "#5cc8ff", smoke: "#9aa7b8", molotov: "#f59f45", he: "#ef6a6a"
};

function safeUrl(u) { return typeof u === "string" && /^https:\/\//.test(u); }
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  if (props) {
    for (const k of Object.keys(props)) {
      const v = props[k];
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "onclick") e.onclick = v;
      else if (k === "title") e.setAttribute("title", String(v));
      else if (k === "href") {
        if (safeUrl(v)) {
          e.setAttribute("href", v);
          e.setAttribute("target", "_blank");
          e.setAttribute("rel", "noopener noreferrer");
        }
      } else e.setAttribute(k, String(v));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : String(kid));
  }
  return e;
}
function svgEl(tag, attrs, ...kids) {
  const e = document.createElementNS(SVG_NS, tag);
  if (attrs) {
    for (const k of Object.keys(attrs)) {
      const v = attrs[k];
      if (v === null || v === undefined) continue;
      e.setAttribute(k, String(v));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return e;
}
(function mountBrandIcon() {
  const holder = document.getElementById("brand-icon");
  holder.replaceChildren(
    svgEl("svg", { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none" },
      svgEl("circle", { cx: 12, cy: 12, r: 8, stroke: COLORS.ct, "stroke-width": 2 }),
      svgEl("line", { x1: 12, y1: 2, x2: 12, y2: 6, stroke: COLORS.tr, "stroke-width": 2, "stroke-linecap": "round" }),
      svgEl("line", { x1: 12, y1: 18, x2: 12, y2: 22, stroke: COLORS.tr, "stroke-width": 2, "stroke-linecap": "round" }),
      svgEl("line", { x1: 2, y1: 12, x2: 6, y2: 12, stroke: COLORS.tr, "stroke-width": 2, "stroke-linecap": "round" }),
      svgEl("line", { x1: 18, y1: 12, x2: 22, y2: 12, stroke: COLORS.tr, "stroke-width": 2, "stroke-linecap": "round" }),
      svgEl("circle", { cx: 12, cy: 12, r: 2, fill: COLORS.ok })
    )
  );
})();

const clamp01 = (x) => Math.max(0, Math.min(1, Number(x) || 0));
const pct = (x, d = 1) => (x === null || x === undefined) ? "—" : (Number(x) * 100).toFixed(d) + "%";
const num = (x, d = 2) => (x === null || x === undefined) ? "—" : Number(x).toFixed(d);
const money = (x) => (x === null || x === undefined) ? "—" : "$" + Math.round(Number(x));
const tag = (s) => el("span", { class: "tag " + (STATUS_CLASS[s] || s) }, STATUS[s] || s);
function tip(key, label) {
  const desc = GLOSSARY[key];
  if (!desc) return null;
  return el("span", { class: "tip", tabindex: "0", "aria-label": (label || key) + ": " + desc },
    "?",
    el("span", { class: "tip-pop", role: "tooltip" }, desc));
}
const labelWithCode = (label, code, tipKey) =>
  el("span", { class: "title-stack" },
    el("span", { style: "display:inline-flex;align-items:center" }, label, tipKey ? tip(tipKey, label) : null),
    code ? el("span", { class: "sub-code" }, code) : null);
(function mountGlossary() {
  const ul = document.getElementById("glossary-list");
  if (!ul) return;
  ul.replaceChildren(...Object.keys(GLOSSARY).map((k) =>
    el("li", null, el("strong", null, k + ": "), GLOSSARY[k])));
})();
const note = (text) => el("p", { class: "muted small", style: "margin:4px 0 0" }, text);
const card = (titleNode, ...kids) => el("div", { class: "card" }, titleNode ? el("div", { class: "card-title" }, titleNode) : null, kids);
const sectionHead = (title, extra) => el("div", { class: "section-head" }, el("h2", { class: "section-title" }, title), extra || null);
const questionHead = (question, sub) => el("div", { class: "question-head" }, el("span", null, question), sub ? el("small", null, sub) : null);
const kvItem = (k, v, tipKey) => el("div", { class: "kv" }, el("div", { class: "k" }, k, tipKey ? tip(tipKey, k) : null), el("div", { class: "v" }, v === null || v === undefined ? "—" : String(v)));
const missingCard = (what) => el("div", { class: "empty-box" }, what + ": não disponível nesta partida (camada ausente no payload armazenado).");
const evChips = (list) => (list && list.length)
  ? el("div", { class: "chips" }, list.map((e) =>
      el("span", { class: "chip", title: e.context || "" },
        el("strong", null, "R" + e.round + " @ " + e.tick),
        e.context ? el("span", { class: "chip-ctx" }, "· " + e.context) : null)))
  : null;

/* ---------- Gráficos SVG Nativos ---------- */
function svgDonut(ratio, opts) {
  const o = opts || {};
  const size = o.size || 72;
  const stroke = o.stroke || 8;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const val = clamp01(ratio);
  const color = o.color || COLORS.ct;
  const label = o.label !== undefined ? o.label : pct(ratio, 0);
  const sub = o.sub || "";
  return svgEl("svg", { width: size, height: size, viewBox: "0 0 " + size + " " + size, role: "img", "aria-label": o.aria || label },
    svgEl("circle", { cx: size / 2, cy: size / 2, r, fill: "none", stroke: COLORS.track, "stroke-width": stroke }),
    svgEl("circle", {
      cx: size / 2, cy: size / 2, r, fill: "none", stroke: color, "stroke-width": stroke,
      "stroke-linecap": "round",
      "stroke-dasharray": (val * c).toFixed(2) + " " + c.toFixed(2),
      transform: "rotate(-90 " + (size / 2) + " " + (size / 2) + ")"
    }),
    svgEl("text", { x: size / 2, y: sub ? size / 2 - 2 : size / 2 + 4, "text-anchor": "middle", fill: "#e6ebf4", "font-size": size >= 84 ? 17 : 13, "font-weight": 700 }, label),
    sub ? svgEl("text", { x: size / 2, y: size / 2 + 13, "text-anchor": "middle", fill: "#8893a8", "font-size": 9 }, sub) : null
  );
}

function svgCompareBar(aLabel, aVal, aColor, bLabel, bVal, bColor, fmtFn) {
  const a = Math.max(0, Number(aVal) || 0);
  const b = Math.max(0, Number(bVal) || 0);
  const sum = a + b;
  const fracA = sum > 0 ? a / sum : 0.5;
  const w = 360, h = 42, barY = 20, barH = 14;
  const wA = Math.round(fracA * w);
  const fmt = fmtFn || ((v) => String(v));
  return svgEl("svg", { class: "svg-block", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": aLabel + " vs " + bLabel },
    svgEl("text", { x: 0, y: 12, fill: aColor, "font-size": 11, "font-weight": 700 }, aLabel + " " + fmt(a)),
    svgEl("text", { x: w, y: 12, "text-anchor": "end", fill: bColor, "font-size": 11, "font-weight": 700 }, fmt(b) + " " + bLabel),
    svgEl("rect", { x: 0, y: barY, width: w, height: barH, rx: 7, fill: COLORS.track }),
    wA > 0 ? svgEl("rect", { x: 0, y: barY, width: Math.max(4, wA - 1), height: barH, rx: 7, fill: aColor }) : null,
    (w - wA) > 0 ? svgEl("rect", { x: wA + 1, y: barY, width: Math.max(4, w - wA - 1), height: barH, rx: 7, fill: bColor }) : null
  );
}

function svgRuleBar(opts) {
  const w = 420, h = 26, barY = 6, barH = 12;
  const val = clamp01(opts.value);
  const ref = opts.ref !== null && opts.ref !== undefined ? clamp01(opts.ref) : null;
  const color = opts.color || COLORS.ct;
  const hasCi = opts.ciLow !== undefined && opts.ciHigh !== undefined && opts.ciLow !== null && opts.ciHigh !== null;
  const xLow = hasCi ? Math.round(clamp01(opts.ciLow) * w) : 0;
  const xHigh = hasCi ? Math.round(clamp01(opts.ciHigh) * w) : 0;
  const xRef = ref !== null ? Math.max(2, Math.min(w - 2, Math.round(ref * w))) : 0;
  return svgEl("svg", { class: "svg-block", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": opts.aria || "barra de regra" },
    svgEl("rect", { x: 0, y: barY, width: w, height: barH, rx: 6, fill: COLORS.track }),
    val > 0 ? svgEl("rect", { x: 0, y: barY, width: Math.max(3, Math.round(val * w)), height: barH, rx: 6, fill: color }) : null,
    hasCi ? svgEl("line", { x1: xLow, y1: barY + barH / 2, x2: xHigh, y2: barY + barH / 2, stroke: "#e6ebf4", "stroke-width": 2, opacity: 0.75 }) : null,
    hasCi ? svgEl("line", { x1: xLow, y1: barY + 2, x2: xLow, y2: barY + barH - 2, stroke: "#e6ebf4", "stroke-width": 2, opacity: 0.85 }) : null,
    hasCi ? svgEl("line", { x1: xHigh, y1: barY + 2, x2: xHigh, y2: barY + barH - 2, stroke: "#e6ebf4", "stroke-width": 2, opacity: 0.85 }) : null,
    ref !== null ? svgEl("line", { x1: xRef, y1: 1, x2: xRef, y2: h - 1, stroke: "#f8fafc", "stroke-width": 2, "stroke-dasharray": "3 2" }) : null
  );
}

function svgHorizontalBars(items, opts) {
  const o = opts || {};
  const labelW = o.labelW || 112;
  const valW = o.valW || 92;
  const barW = 200;
  const totalW = labelW + barW + valW;
  const rowH = 26;
  const h = Math.max(rowH, items.length * rowH + 4);
  const maxVal = o.maxVal || Math.max(0.01, ...items.map((it) => Number(it.value) || 0));
  const nodes = [];
  items.forEach((it, idx) => {
    const y = idx * rowH + 4;
    const frac = maxVal > 0 ? clamp01((Number(it.value) || 0) / maxVal) : 0;
    const fill = it.color || COLORS.ct;
    nodes.push(
      svgEl("text", { x: 0, y: y + 14, fill: "#cbd5e1", "font-size": 11 }, it.label),
      svgEl("rect", { x: labelW, y: y + 4, width: barW, height: 12, rx: 6, fill: COLORS.track }),
      frac > 0 ? svgEl("rect", { x: labelW, y: y + 4, width: Math.max(3, Math.round(frac * barW)), height: 12, rx: 6, fill }) : null,
      svgEl("text", { x: totalW, y: y + 14, "text-anchor": "end", fill: "#94a3b8", "font-size": 11, "font-family": "ui-monospace,Consolas,monospace" }, it.text || pct(it.value, 0))
    );
  });
  return svgEl("svg", { class: "svg-block", viewBox: "0 0 " + totalW + " " + h, role: "img", "aria-label": o.aria || "gráfico de barras" }, nodes);
}

function svgStackedUtility(byType, total) {
  const segs = [
    ["Flash", Number(byType.flash) || 0, COLORS.flash],
    ["Smoke", Number(byType.smoke) || 0, COLORS.smoke],
    ["Molotov", Number(byType.molotov) || 0, COLORS.molotov],
    ["HE", Number(byType.he) || 0, COLORS.he],
  ];
  const sum = segs.reduce((acc, s) => acc + s[1], 0);
  const w = 380, h = 24, barY = 4, barH = 16;
  const kids = [svgEl("rect", { x: 0, y: barY, width: w, height: barH, rx: 8, fill: COLORS.track })];
  if (sum > 0) {
    let cursor = 0;
    segs.forEach((s) => {
      if (s[1] <= 0) return;
      const sw = Math.max(3, (s[1] / sum) * w);
      kids.push(svgEl("rect", { x: cursor.toFixed(1), y: barY, width: Math.max(1, sw - (cursor + sw < w ? 1 : 0)).toFixed(1), height: barH, fill: s[2] }));
      cursor += sw;
    });
  }
  const legend = el("div", { class: "legend" }, segs.map((s) =>
    el("span", { class: "legend-item" },
      el("span", { class: "swatch", style: "background:" + s[2] }),
      s[0] + " " + s[1])
  ), el("span", { class: "legend-item" }, "Total: " + (total !== undefined ? total : sum)));
  return el("div", { class: "chart-box" },
    svgEl("svg", { class: "svg-block", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": "Utilitárias perdidas na morte" }, kids),
    legend
  );
}

/* ---------- API & Estado ---------- */
async function api(path) {
  const r = await fetch(path, { headers: { Accept: "application/json" } });
  let data = null;
  try { data = await r.json(); } catch (e) { data = { error: "Resposta inválida do servidor." }; }
  return { ok: r.ok, status: r.status, data };
}
function query(extra) {
  const p = new URLSearchParams();
  if (state.player) p.set("focus_steamid", state.player);
  if (state.map) p.set("map", state.map);
  for (const k of Object.keys(extra || {})) p.set(k, extra[k]);
  const s = p.toString();
  return s ? "?" + s : "";
}
function filteredMatches() {
  return state.matches.filter((m) =>
    (!state.player || m.focus_steamid === state.player) &&
    (!state.map || m.map === state.map)
  );
}
function setNavActive(view) {
  state.view = view;
  document.getElementById("nav-overview").classList.toggle("active", view === "overview");
  document.getElementById("nav-matches").classList.toggle("active", view === "matches" || view === "detail");
}
function showError(msg) { app.replaceChildren(el("div", { class: "error-box" }, msg)); }

function fillSelect(sel, options, current) {
  sel.replaceChildren(...options.map(([v, label]) => {
    const o = el("option", { value: v }, label);
    if (v === current) o.selected = true;
    return o;
  }));
}
function buildFilters() {
  const players = new Map();
  const maps = new Set();
  for (const m of state.matches) {
    const prev = players.get(m.focus_steamid);
    players.set(m.focus_steamid, m.player_name || (prev || ""));
    maps.add(m.map);
  }
  const popts = [["", "Todos os jogadores"]].concat(
    [...players.entries()].sort((a, b) => a[0].localeCompare(b[0]))
      .map(([sid, name]) => [sid, name ? name + " (" + sid.slice(-6) + ")" : sid])
  );
  const mopts = [["", "Todos os mapas"]].concat([...maps].sort().map((m) => [m, m]));
  fillSelect(document.getElementById("f-player"), popts, state.player);
  fillSelect(document.getElementById("f-map"), mopts, state.map);
  document.getElementById("nav-matches-count").textContent = String(filteredMatches().length);
}

function guidedEmpty(message, showClear) {
  const actions = [];
  if (showClear && (state.player || state.map)) {
    actions.push(el("button", {
      class: "btn-primary", type: "button",
      onclick: () => {
        state.player = ""; state.map = "";
        buildFilters();
        if (state.view === "matches") showMatchesList(); else showOverview();
      }
    }, "Limpar filtros"));
  }
  return el("div", { class: "empty-box" },
    el("p", { style: "margin:0 0 6px;color:var(--text);font-weight:600" }, message),
    el("p", { class: "small muted", style: "margin:0" }, "Para adicionar partidas ao histórico local, execute:"),
    el("code", { class: "code-pill" }, "cs2-agent db ingest <entradas>"),
    actions.length ? el("div", { class: "empty-actions" }, actions) : null);
}

function matchCard(m, known) {
  const name = (known && known.player_name) ? known.player_name : "";
  const isBundle = known ? known.payload_kind === "diagnose_bundle" : false;
  const rules = m.triggered_rules || [];
  const wr = (m.rounds_won + m.rounds_lost) > 0 ? m.rounds_won / (m.rounds_won + m.rounds_lost) : 0;
  const kd = m.deaths > 0 ? m.kills / m.deaths : m.kills;
  return el("div", { class: "card hover", onclick: () => showMatch(m.demo_sha256, m.focus_steamid, m.ruleset_version) },
    el("div", { class: "match-card-top" },
      el("div", null,
        el("div", { class: "match-map" }, m.map),
        el("div", { class: "match-player" }, (name ? name + " · " : "") + m.focus_steamid)),
      el("span", { class: "tag " + (isBundle ? "low" : "muted-tag") }, isBundle ? "Completa" : "Básica")),
    el("div", { class: "match-score" },
      el("div", null,
        el("span", { class: "big" }, m.rounds_won + "–" + m.rounds_lost),
        el("span", { class: "muted small" }, "  " + pct(wr, 0) + " vitórias")),
      el("div", { class: "muted small" }, "v" + m.ruleset_version + " · " + m.rounds_valid + "/" + m.rounds_total + " rds")),
    el("div", { class: "match-stats" },
      el("span", null, "K/D/A ", el("strong", null, m.kills + "/" + m.deaths + "/" + m.assists)),
      el("span", null, "K/D ", el("strong", null, num(kd)))),
    el("div", { class: "chips" },
      rules.length
        ? rules.map((rid) => el("span", { class: "chip rule", title: rid }, ruleLabel(rid)))
        : el("span", { class: "chip clean" }, "✓ Sem pontos críticos"))
  );
}

/* ---------- Visão Geral ---------- */
function auxInsightsCards(ins) {
  const ctColor = COLORS.ct, trColor = COLORS.tr;
  const sideCard = card(
    el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px" },
      labelWithCode("Desempenho CT vs T", "Defesa vs Ataque"), tag(ins.side_status)),
    el("div", { style: "margin-bottom:8px" }, el("div", { class: "small muted", style: "margin-bottom:4px" }, "Taxa de vitórias por lado"), svgCompareBar("CT", ins.ct_win_rate, ctColor, "T", ins.t_win_rate, trColor, (v) => pct(v, 0))),
    el("div", null, el("div", { class: "small muted", style: "margin-bottom:4px" }, "Abates por morte (K/D) por lado"), svgCompareBar("CT", ins.ct_kd, ctColor, "T", ins.t_kd, trColor, (v) => num(v, 2))),
    el("div", { class: "kv-grid" },
      kvItem("Rounds CT / T", ins.ct_rounds_valid + " / " + ins.t_rounds_valid),
      kvItem("Diferença vitórias", (ins.delta_win_rate >= 0 ? "+" : "") + pct(ins.delta_win_rate)),
      kvItem("Abertura CT / T", (ins.ct_opening_diff >= 0 ? "+" : "") + ins.ct_opening_diff + " / " + (ins.t_opening_diff >= 0 ? "+" : "") + ins.t_opening_diff, "OpDiff"),
      kvItem("Lado mais forte", ins.stronger_side || "Equilibrado"))
  );
  const econCard = card(
    labelWithCode("Vitórias por tipo de compra", "Pós-pistol e economia"),
    ins.economy_bands.length
      ? svgHorizontalBars(ins.economy_bands.map((b) => ({
          label: (ECON_LABELS[b.bucket] || b.bucket) + " (" + b.rounds + ")",
          value: b.win_rate,
          color: b.sufficient_sample ? (b.win_rate >= 0.5 ? COLORS.ok : COLORS.tr) : COLORS.muted,
          text: pct(b.win_rate, 0) + " · KD " + num(b.kd_ratio)
        })), { maxVal: 1, aria: "Vitórias por tipo de compra" })
      : note("Sem dados econômicos agregados."),
    el("div", { class: "legend" },
      el("span", { class: "legend-item" }, "Force buy", tip("Force buy", "Force buy")),
      el("span", { class: "legend-item" }, "Full buy", tip("Full buy", "Full buy"))),
    el("div", { class: "kv-grid" },
      kvItem("Rounds pós-pistol (R2/R14)", ins.post_pistol_eligible_pairs + " par(es)"),
      kvItem("Conversão após vencer", ins.post_pistol_conversions + "/" + ins.post_pistol_wins + " (" + pct(ins.post_pistol_conversion_rate, 0) + ")"),
      kvItem("Vitórias após perder", ins.post_pistol_upsets + "/" + ins.post_pistol_losses))
  );
  const hotspotCard = card(labelWithCode("Regiões mais problemáticas", "Hotspots recorrentes"),
    ins.recurring_hotspots.length
      ? el("div", { class: "hotspot-grid" }, ins.recurring_hotspots.map((h) =>
          el("div", { class: "list-item" },
            el("div", { style: "display:flex;justify-content:space-between;gap:8px;align-items:center" },
              el("strong", null, h.map + " · " + h.name),
              el("span", { class: "tag muted-tag" }, h.kind === "site" ? "Site" : "Zona")),
            note(h.total_occurrences + " ocorrências em " + h.matches_present + " partida(s) · mortes " + h.deaths + " · sem troca " + h.untraded_deaths + " · aberturas perdidas " + h.opening_losses))))
      : note("Nenhuma região atingiu amostra mínima recorrente.")
  );
  return { sideCard, econCard, hotspotCard };
}

function auxCombatCards(c) {
  const adrCard = card(
    el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px" },
      labelWithCode("Dano médio por round", "ADR causado vs sofrido", "ADR"), tag(c.adr_status)),
    svgCompareBar("Causado", c.pooled_adr, COLORS.ok, "Sofrido", c.pooled_adr_taken, COLORS.bad, (v) => num(v, 1)),
    el("div", { class: "kv-grid" },
      kvItem("Saldo / round", (c.pooled_damage_diff_per_round >= 0 ? "+" : "") + num(c.pooled_damage_diff_per_round, 1)),
      kvItem("Rounds válidos", c.pooled_rounds_valid + " (mín " + c.min_rounds_for_adr + ")"),
      kvItem("Fogo amigo", c.total_team_damage_dealt))
  );
  const otherShare = Math.max(0, 1 - (Number(c.pooled_head_hit_rate) || 0) - (Number(c.pooled_legs_hit_rate) || 0));
  const hitCard = card(
    el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px" },
      labelWithCode("Onde seus tiros acertam", "Hitgroups & distância", "HS%"), tag(c.hitgroup_status)),
    svgHorizontalBars([
      { label: "Cabeça", value: c.pooled_head_hit_rate, color: COLORS.ok, text: pct(c.pooled_head_hit_rate) },
      { label: "Corpo / braços", value: otherShare, color: COLORS.ct, text: pct(otherShare) },
      { label: "Pernas", value: c.pooled_legs_hit_rate, color: COLORS.bad, text: pct(c.pooled_legs_hit_rate) },
    ], { maxVal: 1, aria: "Distribuição por região do corpo" }),
    el("div", { class: "small muted", style: "margin:10px 0 4px" }, "Acertos por distância (" + c.pooled_hits_with_distance + " acertos)"),
    svgHorizontalBars(c.distance_buckets.map((b) => ({
      label: b.label,
      value: b.hit_share,
      color: b.sufficient_sample ? COLORS.ct : COLORS.muted,
      text: b.hits + " · HS " + pct(b.head_hit_rate, 0)
    })), { maxVal: 1, labelW: 108, valW: 86, aria: "Acertos por distância" })
  );
  return { adrCard, hitCard };
}

function auxDemoCard(d) {
  return card(
    el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px" },
      labelWithCode("Granadas perdidas e recarga", "Sinais diretos da demo"), tag(d.utility_status)),
    svgStackedUtility(d.by_type, d.total_utilities_lost),
    el("div", { class: "kv-grid" },
      kvItem("Mortes c/ granada", d.pooled_deaths_with_utility + "/" + d.pooled_eligible_deaths + " (" + pct(d.pooled_death_with_utility_rate, 0) + ")"),
      kvItem("Mortes recarregando", d.pooled_deaths_during_reload + "/" + d.pooled_eligible_reloads + " (" + pct(d.pooled_reload_death_rate, 0) + ")"),
      kvItem("Status recarga", STATUS[d.reload_status] || d.reload_status))
  );
}

function auxEconomyKitCard(e) {
  return card(
    el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:8px" },
      labelWithCode("Kit de desarme (CT) e compras", "Disciplina econômica"), tag(e.kit_status)),
    el("div", { class: "kpi-donut" },
      svgDonut(e.pooled_focus_kit_rate, { size: 78, stroke: 8, color: statusColor(e.kit_status), sub: "kit CT", aria: "Posse de kit CT" }),
      el("div", null,
        el("div", { class: "kpi-value" }, e.pooled_focus_kit_rounds + "/" + e.pooled_ct_kit_eligible_rounds),
        el("div", { class: "kpi-sub" }, "Rounds sem kit no time: " + e.pooled_zero_team_kit_rounds),
        el("div", { class: "kpi-sub" }, "Desarmes s/ kit (você/time): " + e.pooled_focus_defuse_without_kit + "/" + e.pooled_team_defuse_without_kit))),
    el("div", { class: "kv-grid" },
      el("div", { class: "kv" },
        el("div", { class: "k", style: "display:flex;align-items:center;justify-content:space-between;gap:6px" }, "Compras desalinhadas", tag(e.economy_status)),
        el("div", { class: "v" }, e.pooled_misaligned_rounds + "/" + e.pooled_eligible_rounds + " (" + pct(e.pooled_misaligned_rate, 0) + ")")),
      kvItem("Média caixa / gasto", money(e.weighted_avg_balance) + " / " + money(e.weighted_avg_spent)),
      kvItem("Forçado sozinho / sub-compra", e.solo_force_total + " / " + e.underbuy_with_cash_total))
  );
}

function pickBestMatchForRule(s, ruleId) {
  const candidates = s.matches.filter((m) => (m.triggered_rules || []).includes(ruleId));
  if (!candidates.length) return s.matches[0] || null;
  candidates.sort((a, b) => (b.triggered_rules.length - a.triggered_rules.length) || (b.rounds_valid - a.rounds_valid));
  return candidates[0];
}

function buildFocusBanner(s) {
  if (s.recurrent_bottlenecks.length) {
    const top = s.recurrent_bottlenecks[0];
    const target = pickBestMatchForRule(s, top.rule_id);
    const openMatch = target
      ? el("button", { class: "btn-primary", type: "button", onclick: () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 0) }, "Abrir recomendações (" + target.map + ")")
      : null;
    const openEv = target
      ? el("button", { class: "btn-secondary", type: "button", onclick: () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 1) }, "Ver lances e auditoria")
      : null;
    return el("div", { class: "focus-banner" },
      el("div", { class: "focus-banner-body" },
        el("div", { class: "focus-eyebrow" }, "● Foco do Treino · Prioridade #1 (" + top.rule_id + ")"),
        el("h3", null, ruleLabel(top.rule_id)),
        el("p", null, ruleAction(top.rule_id) + " Ocorreu em " + top.matches_triggered + " de " + top.matches_evaluated + " partida(s) analisadas (" + pct(top.pooled_raw_rate) + " dos lances elegíveis).")),
      el("div", { class: "cta-group" }, openMatch, openEv));
  }
  const triggeredTrends = s.rule_trends.filter((x) => x.matches_triggered > 0);
  if (triggeredTrends.length) {
    const top = triggeredTrends[0];
    const target = pickBestMatchForRule(s, top.rule_id);
    const names = triggeredTrends.map((x) => ruleLabel(x.rule_id)).join(", ");
    const minRec = s.meta.recurrence_min_matches || 2;
    const openMatch = target
      ? el("button", { class: "btn-primary", type: "button", onclick: () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 0) }, "Abrir recomendações (" + target.map + ")")
      : null;
    const openEv = target
      ? el("button", { class: "btn-secondary", type: "button", onclick: () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 1) }, "Ver lances e auditoria")
      : null;
    return el("div", { class: "focus-banner warn-focus-banner" },
      el("div", { class: "focus-banner-body" },
        el("div", { class: "focus-eyebrow" }, "▲ Foco do Treino · Atenção neste recorte (" + triggeredTrends.length + " regra(s))"),
        el("h3", null, ruleLabel(top.rule_id)),
        el("p", null, ruleAction(top.rule_id) + " Disparado(s) neste recorte: " + names + ". Recorrência exige " + minRec + "+ partidas.")),
      el("div", { class: "cta-group" }, openMatch, openEv));
  }
  const hasInsufficient = s.rule_trends.some((x) => x.matches_insufficient > 0 && x.matches_ok === 0);
  if (hasInsufficient) {
    return el("div", { class: "focus-banner muted-banner" },
      el("div", { class: "focus-banner-body" },
        el("div", { class: "focus-eyebrow" }, "○ Foco do Treino · Coleta de dados"),
        el("h3", null, "Ainda faltam mais rounds para apontar um gargalo recorrente"),
        el("p", null, "Ingira mais partidas para que os indicadores atinjam amostra confiável sem gerar alertas falsos.")));
  }
  return el("div", { class: "focus-banner ok-banner" },
    el("div", { class: "focus-banner-body" },
      el("div", { class: "focus-eyebrow" }, "✓ Foco do Treino · Tudo sob controle"),
      el("h3", null, "Nenhum gargalo recorrente confirmado neste recorte"),
      el("p", null, "Mantenha a consistência e clique em uma partida abaixo se quiser revisar detalhes pontuais.")));
}

function buildMultiPlayerWarning(s) {
  const sids = s.meta.focus_steamids || [];
  if (sids.length <= 1) return null;
  const buttons = sids.map((sid) => {
    const known = state.matches.find((x) => x.focus_steamid === sid && x.player_name);
    const label = known && known.player_name ? known.player_name : sid.slice(-6);
    return el("button", {
      class: "player-shortcut", type: "button",
      onclick: () => {
        state.player = sid;
        buildFilters();
        showOverview();
      }
    }, "Filtrar: " + label);
  });
  return el("div", { class: "warn-banner" },
    el("div", null,
      el("strong", null, "▲ Atenção: " + sids.length + " jogadores misturados neste resumo. "),
      el("span", { class: "small" }, "Para avaliar sua evolução individual, selecione um único jogador:")),
    el("div", { class: "chips", style: "margin:0" }, buttons));
}

async function showOverview() {
  setNavActive("overview");
  app.replaceChildren(el("p", { class: "muted" }, "Carregando visão consolidada…"));
  const r = await api("/api/summary" + query());
  if (!r.ok) {
    app.replaceChildren(guidedEmpty(r.data.error || "Nenhuma partida encontrada para os filtros atuais.", true));
    return;
  }
  const s = r.data, t = s.totals, a = s.auxiliary_signals;
  const openDiff = t.opening_kills - t.opening_deaths;
  const frag = [
    el("div", { class: "page-head" },
      el("div", null,
        el("h2", { class: "page-title" }, "Visão Geral"),
        el("p", { class: "page-sub" }, s.status_note)),
      el("span", { class: "tag muted-tag" }, "Ruleset " + s.meta.ruleset_versions.join(", ")))
  ];

  const multiWarn = buildMultiPlayerWarning(s);
  if (multiWarn) frag.push(multiWarn);
  frag.push(buildFocusBanner(s));

  /* Grupo 1: Como estou no geral? */
  frag.push(questionHead("Como estou no geral?", "Resultados acumulados do recorte selecionado"));
  const kpis = [
    card(labelWithCode("Taxa de vitórias", "Win Rate"),
      el("div", { class: "kpi-donut" },
        svgDonut(t.win_rate, { size: 70, stroke: 7, color: t.win_rate >= 0.5 ? COLORS.ok : COLORS.bad, sub: "WR", aria: "Taxa de vitórias" }),
        el("div", null,
          el("div", { class: "kpi-value" }, t.rounds_won + "–" + t.rounds_lost),
          el("div", { class: "kpi-sub" }, t.matches_total + " partida(s)")))),
    card(labelWithCode("Rounds válidos", "Sem descontar AFK/pausas"), el("div", { class: "kpi-value" }, t.rounds_valid + "/" + t.rounds_total), el("div", { class: "kpi-sub" }, t.rounds_excluded + " excluído(s)")),
    card(labelWithCode("Abates por morte", "K/D acumulado"), el("div", { class: "kpi-value" }, num(t.kd_ratio)), el("div", { class: "kpi-sub" }, t.kills + "K / " + t.deaths + "D / " + t.assists + "A")),
    card(labelWithCode("Saldo de aberturas", "OpDiff", "OpDiff"), el("div", { class: "kpi-value", style: "color:" + (openDiff >= 0 ? COLORS.ok : COLORS.bad) }, (openDiff > 0 ? "+" : "") + openDiff), el("div", { class: "kpi-sub" }, t.opening_kills + " venc. / " + t.opening_deaths + " perd.")),
  ];
  if (a && a.economy_signals) {
    const es = a.economy_signals;
    kpis.push(card(
      el("span", { style: "display:flex;align-items:center;justify-content:space-between;width:100%;gap:6px" },
        labelWithCode("Posse de kit CT", "Desarme rápido"), tag(es.kit_status)),
      el("div", { class: "kpi-donut" },
        svgDonut(es.pooled_focus_kit_rate, { size: 70, stroke: 7, color: statusColor(es.kit_status), sub: "KIT", aria: "Posse de kit CT" }),
        el("div", null,
          el("div", { class: "kpi-value" }, es.pooled_focus_kit_rounds + "/" + es.pooled_ct_kit_eligible_rounds),
          el("div", { class: "kpi-sub" }, es.pooled_zero_team_kit_rounds + " rd(s) sem kit")))));
  }
  frag.push(el("div", { class: "kpi-grid" }, kpis));

  /* Grupo 2: Onde estão os pontos de atenção? */
  const triggeredTrends = s.rule_trends.filter((x) => x.matches_triggered > 0);
  const minRec = s.meta.recurrence_min_matches || 2;
  frag.push(questionHead("Onde estão os pontos de atenção?", s.recurrent_bottlenecks.length ? "Prioridades repetidas em várias partidas" : (triggeredTrends.length ? "Gargalos disparados neste recorte (recorrência exige " + minRec + "+ partidas)" : "Prioridades repetidas em várias partidas")));
  if (s.recurrent_bottlenecks.length) {
    frag.push(el("div", { class: "grid-2" }, s.recurrent_bottlenecks.map((b) => {
      const target = pickBestMatchForRule(s, b.rule_id);
      return el("div", {
        class: "card hover",
        onclick: target ? () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 0) : null
      },
        el("div", { class: "bn-head" },
          el("span", { class: "bn-rank" }, "#" + b.rank + " · " + b.rule_id),
          el("span", { class: "tag notable" }, "● " + b.matches_triggered + "/" + b.matches_evaluated + " partidas")),
        el("h3", { class: "bn-title" }, ruleLabel(b.rule_id)),
        el("p", { class: "small muted", style: "margin:0 0 8px" }, ruleAction(b.rule_id)),
        svgRuleBar({ value: b.pooled_raw_rate, ref: ruleRef(b.rule_id), color: COLORS.bad, aria: b.rule_id + " taxa agregada" }),
        el("div", { class: "bn-meta" },
          el("span", null, "Taxa agr. ", el("strong", null, pct(b.pooled_raw_rate))),
          el("span", null, "Freq. ", el("strong", null, pct(b.trigger_frequency, 0))),
          el("span", null, "Conf. ", el("strong", null, num(b.mean_confidence)))),
        el("div", { class: "chips" }, b.maps_triggered.map((mp) => el("span", { class: "chip" }, mp))));
    })));
  } else if (triggeredTrends.length) {
    frag.push(el("div", { class: "grid-2" }, triggeredTrends.map((x, idx) => {
      const target = pickBestMatchForRule(s, x.rule_id);
      const refVal = ruleRef(x.rule_id);
      return el("div", {
        class: "card hover",
        onclick: target ? () => showMatch(target.demo_sha256, target.focus_steamid, target.ruleset_version, 0) : null
      },
        el("div", { class: "bn-head" },
          el("span", { class: "bn-rank" }, "#" + (idx + 1) + " · " + x.rule_id),
          el("span", { class: "tag medium" }, "▲ " + x.matches_triggered + "/" + x.matches_evaluated + " partida (recorrência " + minRec + "+)")),
        el("h3", { class: "bn-title" }, ruleLabel(x.rule_id)),
        el("p", { class: "small muted", style: "margin:0 0 8px" }, ruleAction(x.rule_id)),
        svgRuleBar({ value: x.pooled_raw_rate, ref: refVal, color: COLORS.warn, aria: x.rule_id + " taxa observada" }),
        el("div", { class: "bn-meta" },
          el("span", null, "Taxa obs. ", el("strong", null, pct(x.pooled_raw_rate))),
          refVal !== null ? el("span", null, "Ref. ", el("strong", null, pct(refVal, 0))) : null,
          el("span", null, "Amostra ", el("strong", null, x.total_hits + "/" + x.total_eligible))),
        el("div", { class: "chips" }, x.maps_triggered.map((mp) => el("span", { class: "chip" }, mp))));
    })));
  } else {
    frag.push(el("div", { class: "empty-box" }, "✓ Nenhum gargalo recorrente confirmado para o critério mínimo."));
  }

  frag.push(sectionHead("Visão de todas as regras", el("span", { class: "small muted" }, "barra = taxa observada · linha tracejada = referência do ruleset")));
  frag.push(el("div", { class: "card" }, s.rule_trends.map((x) => {
    const refVal = ruleRef(x.rule_id);
    const barColor = x.is_recurrent ? COLORS.bad : (x.matches_triggered > 0 ? COLORS.warn : (x.matches_ok > 0 ? COLORS.ok : COLORS.muted));
    const badgeStatus = x.is_recurrent ? "triggered" : (x.matches_triggered > 0 ? "medium" : (x.matches_ok > 0 ? "ok" : "insufficient_data"));
    return el("div", { class: "rule-row" },
      el("div", { class: "rule-row-head" },
        el("div", null,
          el("strong", null, ruleLabel(x.rule_id)),
          el("span", { class: "sigla", style: "margin-left:8px" }, x.rule_id)),
        el("div", { style: "display:flex;gap:8px;align-items:center" },
          el("span", { class: "small muted" }, "Taxa " + pct(x.pooled_raw_rate) + (refVal !== null ? " · ref " + pct(refVal, 0) : "") + " · " + x.total_hits + "/" + x.total_eligible),
          tag(badgeStatus))),
      svgRuleBar({ value: x.pooled_raw_rate, ref: refVal, color: barColor, aria: x.rule_id + " taxa observada" }),
      note("Disparos " + x.matches_triggered + " · OK " + x.matches_ok + " · Amostra baixa " + x.matches_insufficient + " · Freq. " + pct(x.trigger_frequency, 0)));
  })));

  /* Grupos 3 e 4: Combate e sobrevivência / Economia e utilitárias */
  if (a) {
    const insCards = a.insights ? auxInsightsCards(a.insights) : null;
    const combatCards = a.combat_signals ? auxCombatCards(a.combat_signals) : null;

    const group3 = [];
    if (insCards) group3.push(insCards.sideCard);
    if (combatCards) group3.push(combatCards.adrCard, combatCards.hitCard);
    if (insCards) group3.push(insCards.hotspotCard);
    if (group3.length) {
      frag.push(questionHead("Combate e sobrevivência", "Lados, dano, mira e regiões críticas"));
      frag.push(el("div", { class: "grid-2" }, group3));
    }

    const group4 = [];
    if (insCards) group4.push(insCards.econCard);
    if (a.economy_signals) group4.push(auxEconomyKitCard(a.economy_signals));
    if (a.demo_signals) group4.push(auxDemoCard(a.demo_signals));
    if (group4.length) {
      frag.push(questionHead("Economia e utilitárias", "Compras, kit CT, granadas e recarga"));
      frag.push(el("div", { class: "grid-2" }, group4));
    }

    if (a.steam_profiles && a.steam_profiles.length) {
      frag.push(el("div", { class: "card", style: "margin-top:12px" },
        el("div", { class: "card-title" }, "Perfis Steam (opcional)"),
        el("div", { class: "grid-3" }, a.steam_profiles.map((sp) =>
          el("div", { class: "list-item" },
            el("div", { style: "display:flex;justify-content:space-between;gap:8px;align-items:center" },
              el("strong", null, sp.persona_name || sp.steamid),
              tag(sp.status)),
            note(sp.steamid + " · CS2: " + (sp.playtime_forever_hours === null ? "—" : sp.playtime_forever_hours + "h") + " · VAC: " + (sp.vac_banned === null ? "—" : (sp.vac_banned ? "sim" : "não"))))))));
    }
    if (a.insufficient_data_notes && a.insufficient_data_notes.length) {
      frag.push(el("div", { class: "card", style: "margin-top:12px" },
        el("div", { class: "card-title" }, "Avisos de amostra baixa"),
        el("ul", { class: "note-list" }, a.insufficient_data_notes.map((n) => el("li", null, n)))));
    }
  }

  /* Partidas consolidadas em cards clicáveis */
  frag.push(sectionHead("Partidas analisadas", el("span", { class: "small muted" }, "clique em um card para abrir resumo e lances")));
  frag.push(el("div", { class: "grid-3" }, s.matches.map((m) => {
    const known = state.matches.find((x) => x.demo_sha256 === m.demo_sha256 && x.focus_steamid === m.focus_steamid && x.ruleset_version === m.ruleset_version);
    return matchCard(m, known);
  })));
  app.replaceChildren(...frag);
}

/* ---------- Lista de Partidas ---------- */
function showMatchesList() {
  setNavActive("matches");
  const list = filteredMatches();
  const frag = [
    el("div", { class: "page-head" },
      el("div", null,
        el("h2", { class: "page-title" }, "Partidas"),
        el("p", { class: "page-sub" }, list.length + " partida(s) correspondente(s) aos filtros ativos")))
  ];
  if (!list.length) {
    frag.push(guidedEmpty("Nenhuma partida encontrada para os filtros selecionados.", true));
  } else {
    frag.push(el("div", { class: "grid-3" }, list.map((m) => matchCard(m, m))));
  }
  app.replaceChildren(...frag);
}

/* ---------- Detalhe da Partida ---------- */
function tabSummaryAndRecs(rep, recs) {
  const frag = [];
  if (rep.priorities.length) {
    frag.push(sectionHead("O que treinar primeiro nesta partida"));
    frag.push(el("div", { class: "grid-2" }, rep.priorities.map((p) =>
      el("div", { class: "card" },
        el("div", { class: "bn-head" },
          el("span", { class: "bn-rank" }, "#" + p.rank + " · " + p.rule_id),
          tag(p.severity)),
        el("h3", { class: "bn-title" }, ruleLabel(p.rule_id)),
        el("p", { class: "small", style: "margin:4px 0 8px" }, p.recommended_focus),
        note("Confiança " + num(p.confidence) + " · Impacto " + num(p.impact_score, 4)),
        evChips(p.evidence_sample)))));
  } else {
    frag.push(el("div", { class: "focus-banner ok-banner" },
      el("div", { class: "focus-banner-body" },
        el("div", { class: "focus-eyebrow" }, "✓ Resumo da partida"),
        el("h3", null, rep.insufficient_data_rules.length ? "Amostra insuficiente para apontar prioridades" : "Nenhum gargalo crítico confirmado"),
        el("p", null, rep.status_note))));
  }

  frag.push(sectionHead("Materiais e exercícios recomendados"));
  if (!recs) {
    frag.push(missingCard("Recomendações"));
  } else if (recs.groups.length) {
    frag.push(note("Catálogo v" + recs.catalog_version + " · " + recs.guidance_note));
    recs.groups.forEach((g) => {
      frag.push(el("div", null,
        sectionHead("#" + g.rank + " " + ruleLabel(g.rule_id), el("span", { class: "sigla" }, g.rule_id)),
        el("div", { class: "grid-2" }, g.items.map((it) =>
          el("div", { class: "card" },
            it.timestamped_url || it.url ? el("a", { class: "rec-link", href: it.timestamped_url || it.url }, it.title) : el("strong", null, it.title),
            note(it.kind + " · " + it.level + " · " + it.source + " · mapa " + it.map + (it.start_sec !== null && it.start_sec !== undefined ? " · início " + it.start_sec + "s" : "")),
            el("p", { class: "small", style: "margin:6px 0 2px" }, el("strong", null, "Foco prático: "), it.practical_focus),
            el("p", { class: "small", style: "margin:2px 0 4px" }, el("strong", null, "Quando aplicar: "), it.when_to_apply),
            note(it.match_reason))))));
    });
  } else {
    frag.push(el("div", { class: "empty-box" }, "Sem recomendações vinculadas (nenhum gargalo ou amostra insuficiente)."));
  }
  return el("div", null, frag);
}

function tabDiagnostic(rep) {
  const a = rep.aggregations;
  const ct = a.by_side.CT, tr = a.by_side.T;
  const ctWr = ct.rounds_played ? ct.rounds_won / ct.rounds_played : 0;
  const trWr = tr.rounds_played ? tr.rounds_won / tr.rounds_played : 0;
  return el("div", null,
    el("div", { class: "grid-2" },
      card("CT vs T",
        svgCompareBar("CT", ctWr, COLORS.ct, "T", trWr, COLORS.tr, (v) => pct(v, 0)),
        el("div", { class: "kv-grid" },
          kvItem("CT", ct.rounds_won + "V-" + (ct.rounds_played - ct.rounds_won) + "D · " + ct.kills + "/" + ct.deaths + "/" + ct.assists),
          kvItem("T", tr.rounds_won + "V-" + (tr.rounds_played - tr.rounds_won) + "D · " + tr.kills + "/" + tr.deaths + "/" + tr.assists))),
      card("Vitórias por tipo de compra",
        svgHorizontalBars(a.by_economy.map((b) => ({
          label: (ECON_LABELS[b.bucket] || b.bucket) + " (" + b.rounds + ")",
          value: b.rounds ? b.wins / b.rounds : 0,
          color: (b.rounds && b.wins / b.rounds >= 0.5) ? COLORS.ok : COLORS.tr,
          text: b.wins + "V-" + (b.rounds - b.wins) + "D · " + b.kills + "/" + b.deaths
        })), { maxVal: 1, aria: "Economia por faixa" }))),
    sectionHead("Auditoria técnica de regras (L5)", el("span", { class: "small muted" }, "barra = taxa bruta · tracejado = referência · traço branco = IC95%")),
    el("div", { class: "card" }, rep.evaluations.map((e) =>
      el("div", { class: "rule-row" },
        el("div", { class: "rule-row-head" },
          el("div", null, el("strong", null, ruleLabel(e.rule_id)), el("span", { class: "sigla", style: "margin-left:8px" }, e.rule_id)),
          el("div", { style: "display:flex;gap:8px;align-items:center" },
            el("span", { class: "small muted" }, e.metric.hits + "/" + e.metric.eligible + " (mín " + e.min_samples + ") · ref " + pct(e.reference_rate)),
            tag(e.status))),
        svgRuleBar({ value: e.metric.raw_rate, ref: e.reference_rate, ciLow: e.metric.ci_low, ciHigh: e.metric.ci_high, color: e.status === "triggered" ? COLORS.bad : (e.status === "ok" ? COLORS.ok : COLORS.muted), aria: e.rule_id + " auditoria" }),
        note(e.reason)))),
    rep.findings.length ? [
      sectionHead("Achados detalhados com lances"),
      el("div", { class: "list-clean" }, rep.findings.map((f) =>
        el("div", { class: "card" },
          el("div", { class: "bn-head" }, el("strong", null, ruleLabel(f.rule_id) + " (", el("span", { class: "rule-id" }, f.rule_id), ")"), tag(f.severity)),
          el("p", { class: "small", style: "margin:4px 0" }, f.summary),
          el("div", { class: "kv-grid" },
            kvItem("Confiança", num(f.confidence)),
            kvItem("Taxa bruta", pct(f.metric.raw_rate)),
            kvItem("Taxa ajustada", pct(f.metric.shrunk_rate), "Taxa ajustada"),
            kvItem("Faixa provável", pct(f.metric.ci_low) + " – " + pct(f.metric.ci_high), "IC95%")),
          evChips(f.evidence))))
    ] : null
  );
}

function tabInsights(i) {
  if (!i) return missingCard("Leitura contextual");
  const sa = i.side_asymmetry, pp = i.economy_profile.post_pistol_conversion;
  return el("div", null,
    el("div", { class: "grid-2" },
      card("CT vs T",
        svgCompareBar("CT", sa.ct.win_rate, COLORS.ct, "T", sa.t.win_rate, COLORS.tr, (v) => pct(v, 0)),
        el("div", { style: "margin-top:8px" }, svgCompareBar("CT K/D", sa.ct.kd_ratio, COLORS.ct, "T K/D", sa.t.kd_ratio, COLORS.tr, (v) => num(v, 2))),
        note(sa.note)),
      card("Faixas econômicas",
        svgHorizontalBars(i.economy_profile.bands.map((b) => ({
          label: (ECON_LABELS[b.bucket] || b.bucket) + " (" + b.rounds + ")",
          value: b.win_rate,
          color: b.sufficient_sample ? (b.win_rate >= 0.5 ? COLORS.ok : COLORS.tr) : COLORS.muted,
          text: pct(b.win_rate, 0) + " · KD " + num(b.kd_ratio)
        })), { maxVal: 1, aria: "Faixas econômicas da partida" }),
        note(pp.note))),
    pp.details.length ? [
      sectionHead("Pós-pistol (R2 / R14)"),
      el("div", { class: "grid-2" }, pp.details.map((d) =>
        el("div", { class: "card" },
          el("div", { class: "bn-head" }, el("strong", null, "R" + d.pistol_round + " → R" + d.followup_round), el("span", { class: "tag " + (d.focus_side === "CT" ? "ct" : "tr") }, d.focus_side)),
          note("Pistol: " + (d.pistol_won ? "Vitória" : "Derrota") + " · Follow-up (" + d.followup_round_type + "): " + (d.followup_won ? "Vitória" : "Derrota") + " · " + d.outcome_label))))
    ] : null,
    sectionHead("Regiões e bombsites"),
    i.zone_hotspots.length
      ? el("div", { class: "grid-2" }, i.zone_hotspots.map((h) =>
          el("div", { class: "card" },
            el("div", { class: "bn-head" }, el("strong", null, (h.kind === "site" ? "Site " : "Zona ") + h.name), el("span", { class: "tag muted-tag" }, h.occurrences + "x (" + pct(h.share_of_total, 0) + ")")),
            note("Mortes " + h.deaths + " · sem troca " + h.untraded_deaths + " · aberturas perdidas " + h.opening_losses + " · plants " + h.site_plants + " · site " + h.site_focus_wins + "V-" + h.site_focus_losses + "D"),
            evChips(h.evidence))))
      : el("div", { class: "empty-box" }, "Nenhuma região atingiu a amostra mínima."),
    i.highlights.length ? [
      sectionHead("Destaques"),
      el("div", { class: "list-clean" }, i.highlights.map((h) => el("div", { class: "card" }, el("strong", null, h.title), el("p", { class: "small", style: "margin:4px 0" }, h.summary), evChips(h.evidence))))
    ] : null,
    i.insufficient_data_notes.length ? el("div", { class: "card", style: "margin-top:12px" }, el("div", { class: "card-title" }, "Notas de amostra"), el("ul", { class: "note-list" }, i.insufficient_data_notes.map((n) => el("li", null, n)))) : null
  );
}

function tabDemo(d) {
  if (!d) return missingCard("Sinais diretos da demo");
  const u = d.utility_lost_on_death, r = d.deaths_during_reload;
  return el("div", null,
    el("div", { class: "grid-2" },
      card(el("span", null, "Utilitárias perdidas na morte ", tag(u.status)),
        svgStackedUtility(u.by_type, u.total_utilities_lost),
        note(u.summary),
        el("div", { class: "kv-grid" },
          kvItem("Mortes c/ util.", u.deaths_with_utility + "/" + u.eligible_deaths + " (" + pct(u.death_with_utility_rate, 0) + ")"),
          kvItem("Mínimo", u.min_samples)),
        evChips(u.evidence)),
      card(el("span", null, "Mortes durante recarga ", tag(r.status)),
        svgRuleBar({ value: r.reload_death_rate, ref: 0.15, color: r.status === "notable" ? COLORS.bad : COLORS.ok, aria: "Taxa de morte durante recarga" }),
        note(r.summary),
        el("div", { class: "kv-grid" },
          kvItem("Ocorrências", r.deaths_during_reload + "/" + r.eligible_reloads + " (" + pct(r.reload_death_rate, 0) + ")"),
          kvItem("Janela", r.window_s + "s")))),
    u.events.length ? [
      sectionHead("Eventos de utilitária perdida"),
      el("div", { class: "chips" }, u.events.map((e) => el("span", { class: "chip", title: e.utilities.join(", ") }, el("strong", null, "R" + e.round + " @ " + e.tick), el("span", { class: "chip-ctx" }, "· " + (e.zone || "—") + " · " + e.utilities.join(", ")))))
    ] : null,
    r.events.length ? [
      sectionHead("Eventos de morte em recarga"),
      el("div", { class: "chips" }, r.events.map((e) => el("span", { class: "chip" }, el("strong", null, "R" + e.round + " @ " + e.death_tick), el("span", { class: "chip-ctx" }, "· " + e.weapon + " · " + num(e.delta_s) + "s"))))
    ] : null,
    d.insufficient_data_notes.length ? el("div", { class: "card", style: "margin-top:12px" }, el("div", { class: "card-title" }, "Notas de amostra"), el("ul", { class: "note-list" }, d.insufficient_data_notes.map((n) => el("li", null, n)))) : null
  );
}

function tabCombat(c) {
  if (!c) return missingCard("Combate");
  const adr = c.adr_summary, hg = c.hitgroup_distribution, dp = c.distance_profile;
  return el("div", null,
    el("div", { class: "grid-2" },
      card(el("span", null, "ADR causado vs sofrido ", tag(adr.status)),
        svgCompareBar("Causado", adr.adr, COLORS.ok, "Sofrido", adr.adr_taken, COLORS.bad, (v) => num(v, 1)),
        note(adr.summary),
        el("div", { class: "kv-grid" },
          kvItem("Saldo / round", (adr.damage_diff_per_round >= 0 ? "+" : "") + num(adr.damage_diff_per_round, 1)),
          kvItem("Rounds válidos", adr.rounds_valid),
          kvItem("Fogo amigo", adr.team_damage_dealt)),
        evChips(adr.top_rounds_evidence)),
      card(el("span", null, "Hitgroups ", tag(hg.status)),
        svgHorizontalBars(hg.buckets.map((b) => ({
          label: HIT_LABELS[b.hitgroup] || b.hitgroup,
          value: b.hit_share,
          color: b.hitgroup === "head" ? COLORS.ok : (b.hitgroup === "legs" ? COLORS.bad : COLORS.ct),
          text: b.hits + " · " + pct(b.hit_share, 0)
        })), { maxVal: 1, aria: "Distribuição por hitgroup" }),
        note(hg.summary), evChips(hg.evidence))),
    el("div", { class: "card", style: "margin-top:12px" },
      el("div", { class: "card-title" }, el("span", null, "Dano por distância ", tag(dp.status))),
      svgHorizontalBars(dp.buckets.map((b) => ({
        label: b.label,
        value: b.hit_share,
        color: b.sufficient_sample ? COLORS.ct : COLORS.muted,
        text: b.hits + " hits · HS " + pct(b.head_hit_rate, 0) + " · " + num(b.avg_damage_per_hit, 1) + "/hit"
      })), { maxVal: 1, labelW: 112, valW: 136, aria: "Dano por distância" }),
      note(dp.summary), evChips(dp.evidence)),
    c.insufficient_data_notes.length ? el("div", { class: "card", style: "margin-top:12px" }, el("div", { class: "card-title" }, "Notas de amostra"), el("ul", { class: "note-list" }, c.insufficient_data_notes.map((n) => el("li", null, n)))) : null
  );
}

function tabEconomy(e) {
  if (!e) return missingCard("Economia e kit CT");
  const ie = e.individual_economy, dk = e.defuse_kit_discipline;
  return el("div", null,
    el("div", { class: "grid-2" },
      card(el("span", null, "Posse de kit CT ", tag(dk.status)),
        el("div", { class: "kpi-donut" },
          svgDonut(dk.focus_kit_rate, { size: 84, stroke: 9, color: statusColor(dk.status), sub: "kit CT", aria: "Posse de kit CT" }),
          el("div", null,
            el("div", { class: "kpi-value" }, dk.focus_kit_rounds + "/" + dk.ct_kit_eligible_rounds),
            el("div", { class: "kpi-sub" }, "Sem kit no time: " + dk.zero_team_kit_buy_rounds),
            el("div", { class: "kpi-sub" }, "Defuses s/ kit: " + dk.focus_defuse_without_kit + " (foco) / " + dk.team_defuse_attempts_without_kit + " (time)"))),
        note(dk.summary), evChips(dk.evidence)),
      card(el("span", null, "Economia individual ", tag(ie.status)),
        el("div", { class: "kv-grid" },
          kvItem("Caixa média", money(ie.avg_balance_after_buy)),
          kvItem("Gasto médio", money(ie.avg_spent_per_round)),
          kvItem("Derrotas seguidas máx", ie.max_consecutive_losses),
          kvItem("Rounds elegíveis", ie.eligible_rounds + " (mín " + ie.min_rounds + ")")),
        note(ie.summary), evChips(ie.evidence))),
    ie.events.length ? [
      sectionHead("Compras desalinhadas"),
      el("div", { class: "grid-2" }, ie.events.map((x) =>
        el("div", { class: "card" },
          el("div", { class: "bn-head" }, el("span", { class: "chip" }, el("strong", null, "R" + x.round + " @ " + x.tick)), el("span", { class: "tag " + (x.focus_side === "CT" ? "ct" : "tr") }, x.kind)),
          note("Caixa " + money(x.focus_balance) + " · Gasto " + money(x.focus_spent) + " · Equip " + money(x.focus_equip)),
          el("p", { class: "small", style: "margin:4px 0 0" }, x.reason))))
    ] : null,
    dk.critical_rounds.length ? [
      sectionHead("Rounds críticos sem kit"),
      el("div", { class: "grid-2" }, dk.critical_rounds.map((x) =>
        el("div", { class: "card" },
          el("div", { class: "bn-head" }, el("span", { class: "chip" }, el("strong", null, "R" + x.round + " @ " + x.tick)), el("span", { class: "tag notable" }, x.team_kits_total + " kits no time")),
          note("Caixa " + money(x.focus_balance) + " · Equip " + money(x.focus_equip)),
          el("p", { class: "small", style: "margin:4px 0 0" }, x.reason))))
    ] : null,
    e.insufficient_data_notes.length ? el("div", { class: "card", style: "margin-top:12px" }, el("div", { class: "card-title" }, "Notas de amostra"), el("ul", { class: "note-list" }, e.insufficient_data_notes.map((n) => el("li", null, n)))) : null
  );
}

function tabRecs(r) {
  if (!r) return missingCard("Recomendações");
  return el("div", null,
    note("Catálogo v" + r.catalog_version + " · " + r.guidance_note),
    r.groups.length
      ? r.groups.map((g) => el("div", null,
          sectionHead("#" + g.rank + " " + g.rule_id + " — " + g.title, tag(g.severity)),
          evChips(g.evidence_sample),
          el("div", { class: "grid-2", style: "margin-top:8px" }, g.items.map((it) =>
            el("div", { class: "card" },
              it.timestamped_url || it.url ? el("a", { class: "rec-link", href: it.timestamped_url || it.url }, it.title) : el("strong", null, it.title),
              note(it.kind + " · " + it.level + " · " + it.source + " · mapa " + it.map + (it.start_sec !== null && it.start_sec !== undefined ? " · início " + it.start_sec + "s" : "")),
              el("p", { class: "small", style: "margin:6px 0 2px" }, el("strong", null, "Foco prático: "), it.practical_focus),
              el("p", { class: "small", style: "margin:2px 0 4px" }, el("strong", null, "Quando aplicar: "), it.when_to_apply),
              note(it.match_reason))))))
      : el("div", { class: "empty-box" }, "Sem recomendações vinculadas (nenhum gargalo ou amostra insuficiente).")
  );
}

function tabSteam(s) {
  if (!s) return missingCard("Perfil Steam");
  return el("div", { class: "card" },
    el("div", { class: "bn-head" }, el("strong", null, s.persona_name || s.steamid), tag(s.status)),
    note(s.note),
    el("div", { class: "kv-grid" },
      kvItem("SteamID", s.steamid),
      kvItem("Visibilidade", s.visibility_state),
      kvItem("Horas CS2", s.playtime_forever_hours === null ? null : s.playtime_forever_hours + "h"),
      kvItem("Últimas 2 semanas", s.playtime_2weeks_hours === null ? null : s.playtime_2weeks_hours + "h"),
      kvItem("VAC", s.vac_banned === null ? null : (s.vac_banned ? "sim" : "não")),
      kvItem("Game bans", s.game_bans),
      kvItem("Dias desde o ban", s.days_since_last_ban)));
}

async function showMatch(sha, sid, ruleset, initialTab) {
  setNavActive("detail");
  app.replaceChildren(el("p", { class: "muted" }, "Carregando partida…"));
  const r = await api("/api/matches/" + encodeURIComponent(sha) + "/" + encodeURIComponent(sid) + "?ruleset_version=" + encodeURIComponent(ruleset));
  if (!r.ok) { showError(r.data.error || "Erro ao carregar a partida."); return; }
  const data = r.data;
  const bundle = data.diagnostic ? data : null;
  const rep = bundle ? bundle.diagnostic : data;
  const m = rep.meta, a = rep.aggregations;
  const ct = a.by_side.CT, tr = a.by_side.T;
  const won = ct.rounds_won + tr.rounds_won;
  const played = ct.rounds_played + tr.rounds_played;
  const known = state.matches.find((x) => x.demo_sha256 === sha && x.focus_steamid === sid && x.ruleset_version === ruleset);
  const tabs = [
    ["Resumo & Recomendações", () => tabSummaryAndRecs(rep, bundle && bundle.recommendations)],
    ["Diagnóstico (L5)", () => tabDiagnostic(rep)],
    ["Contexto", () => tabInsights(bundle && bundle.insights)],
    ["Sinais da demo", () => tabDemo(bundle && bundle.demo_signals)],
    ["Combate", () => tabCombat(bundle && bundle.combat_signals)],
    ["Economia e kit", () => tabEconomy(bundle && bundle.economy_signals)],
    ["Steam", () => tabSteam(bundle && bundle.steam_context)],
  ];
  const body = el("div", null);
  const bar = el("div", { class: "tabs" });
  function select(idx) {
    const safeIdx = Math.max(0, Math.min(tabs.length - 1, idx || 0));
    [...bar.children].forEach((b, j) => b.classList.toggle("active", j === safeIdx));
    body.replaceChildren(tabs[safeIdx][1]());
  }
  tabs.forEach((t, idx) => bar.append(el("button", { class: "tab-btn", type: "button", onclick: () => select(idx) }, t[0])));
  app.replaceChildren(
    el("button", { class: "back-btn", type: "button", onclick: showOverview }, "← Voltar à Visão Geral"),
    el("div", { class: "page-head" },
      el("div", null,
        el("h2", { class: "page-title" }, m.map + " · " + ((known && known.player_name) ? known.player_name : m.focus_steamid)),
        el("p", { class: "page-sub" }, m.focus_steamid + " · " + rep.status_note)),
      el("span", { class: "tag " + (bundle ? "low" : "muted-tag") }, bundle ? "Completa (Bundle)" : "Básica (Report)")),
    el("div", { class: "kpi-grid" },
      card(labelWithCode("Taxa de vitórias", "Win Rate"),
        el("div", { class: "kpi-donut" },
          svgDonut(played ? won / played : 0, { size: 64, stroke: 7, color: (played && won / played >= 0.5) ? COLORS.ok : COLORS.bad, sub: "WR" }),
          el("div", null, el("div", { class: "kpi-value" }, won + "–" + (played - won)), el("div", { class: "kpi-sub" }, m.source)))),
      card("Rounds válidos", el("div", { class: "kpi-value" }, a.rounds_valid + "/" + a.rounds_total), el("div", { class: "kpi-sub" }, a.rounds_excluded + " excluído(s)")),
      card("Ruleset", el("div", { class: "kpi-value" }, m.ruleset_version), el("div", { class: "kpi-sub" }, "SHA " + m.demo_sha256.slice(0, 12) + "…")),
      card("Achados", el("div", { class: "kpi-value" }, rep.findings.length), el("div", { class: "kpi-sub" }, rep.insufficient_data_rules.length + " regra(s) com amostra baixa"))),
    bar, body);
  select(initialTab !== undefined ? initialTab : 0);
}

/* ---------- Inicialização ---------- */
document.getElementById("f-player").addEventListener("change", (ev) => {
  state.player = ev.target.value;
  document.getElementById("nav-matches-count").textContent = String(filteredMatches().length);
  if (state.view === "matches") showMatchesList(); else showOverview();
});
document.getElementById("f-map").addEventListener("change", (ev) => {
  state.map = ev.target.value;
  document.getElementById("nav-matches-count").textContent = String(filteredMatches().length);
  if (state.view === "matches") showMatchesList(); else showOverview();
});
document.getElementById("btn-clear").addEventListener("click", () => {
  state.player = ""; state.map = "";
  buildFilters();
  if (state.view === "matches") showMatchesList(); else showOverview();
});
document.getElementById("nav-overview").addEventListener("click", showOverview);
document.getElementById("nav-matches").addEventListener("click", showMatchesList);

(async function init() {
  const r = await api("/api/matches");
  if (!r.ok) { showError(r.data.error || "Falha ao carregar partidas."); return; }
  state.matches = r.data;
  buildFilters();
  if (!state.matches.length) {
    app.replaceChildren(guidedEmpty("Seu histórico local ainda está vazio.", false));
    return;
  }
  showOverview();
})();
</script>
</body>
</html>
"""
