"""Catálogo estruturado e validado de conteúdos curados (vídeos, drills e guias)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator

from cs2_agent.schema import StrictModel

CATALOG_SCHEMA_VERSION = "1.0.0"
DEFAULT_CATALOG_PATH = Path(__file__).resolve().parent / "data" / "curated_catalog.json"

ContentKind = Literal["video", "drill", "guide"]
SkillLevel = Literal["iniciante", "intermediario", "avancado"]
CatalogSide = Literal["CT", "T", "both"]

_FORBIDDEN_URL_TOKENS: tuple[str, ...] = (
    "example.com",
    "example.org",
    "example.net",
    "dqw4w9wgxcq",
    "placeholder",
    "todo",
)


class CatalogEntry(StrictModel):
    """Item curado do catálogo associado a regras e fundamentos do motor."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    source: str = Field(min_length=1)
    kind: ContentKind
    url: str | None = None
    start_sec: int | None = Field(default=None, ge=0)
    end_sec: int | None = Field(default=None, ge=0)
    rule_ids: list[str] = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    map: str = Field(default="all", min_length=1)
    side: CatalogSide = "both"
    level: SkillLevel = "intermediario"
    practical_focus: str = Field(min_length=1)
    when_to_apply: str = Field(min_length=1)
    priority_weight: int = Field(default=50, ge=1, le=100)

    @field_validator("map")
    @classmethod
    def _normalize_map(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("Campo 'map' não pode ser vazio")
        return cleaned

    @field_validator("rule_ids")
    @classmethod
    def _validate_rule_ids(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if len(cleaned) != len(value):
            raise ValueError("rule_ids não pode conter strings vazias")
        return cleaned

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("url não pode ser string vazia; use null quando não houver URL")
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("url não pode conter espaços em branco")
        lowered = cleaned.lower()
        if not (lowered.startswith("https://") or lowered.startswith("http://")):
            raise ValueError("url deve iniciar com https:// ou http://")
        for token in _FORBIDDEN_URL_TOKENS:
            if token in lowered:
                raise ValueError(f"url contém placeholder inválido: '{token}'")
        parts = urlsplit(cleaned)
        if not parts.netloc:
            raise ValueError("url sem domínio válido")
        return cleaned

    @model_validator(mode="after")
    def _validate_entry_consistency(self) -> "CatalogEntry":
        if self.kind == "video" and self.url is None:
            raise ValueError(f"Entrada '{self.id}' com kind='video' exige url válida")
        if self.end_sec is not None:
            if self.start_sec is None:
                raise ValueError(f"Entrada '{self.id}': end_sec definido exige start_sec")
            if self.end_sec <= self.start_sec:
                raise ValueError(
                    f"Entrada '{self.id}': end_sec ({self.end_sec}) deve ser maior que start_sec ({self.start_sec})"
                )
        return self

    def build_timestamped_url(self) -> str | None:
        """Retorna a URL com parâmetro de timestamp (?t=...s) quando aplicável ao YouTube."""
        if self.url is None:
            return None
        if self.start_sec is None:
            return self.url

        parts = urlsplit(self.url)
        host = parts.netloc.lower()
        if "youtube.com" not in host and "youtu.be" not in host:
            return self.url

        query_items = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "t"]
        query_items.append(("t", f"{self.start_sec}s"))
        new_query = urlencode(query_items)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


class CuratedCatalog(StrictModel):
    """Catálogo curado versionado de vídeos, drills e guias práticos."""

    catalog_schema_version: Literal["1.0.0"] = CATALOG_SCHEMA_VERSION
    catalog_version: str = Field(min_length=1)
    entries: list[CatalogEntry]

    @model_validator(mode="after")
    def _validate_unique_ids(self) -> "CuratedCatalog":
        seen: set[str] = set()
        for entry in self.entries:
            if entry.id in seen:
                raise ValueError(f"ID duplicado no catálogo curado: '{entry.id}'")
            seen.add(entry.id)
        return self


def load_catalog(path: str | Path | None = None) -> CuratedCatalog:
    """Carrega e valida estritamente o catálogo curado a partir de um arquivo JSON."""
    target = DEFAULT_CATALOG_PATH if path is None else Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"Arquivo de catálogo não encontrado: {target}")
    return CuratedCatalog.model_validate_json(target.read_text(encoding="utf-8"))


def export_catalog_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de CuratedCatalog."""
    return CuratedCatalog.model_json_schema()
