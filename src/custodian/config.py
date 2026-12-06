"""Typed loading for the prototype's YAML configuration bundle."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal, TypeVar
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from custodian.core.enums import FeatureFamily, ReplayMode

ConfigType = TypeVar("ConfigType", bound=BaseModel)


class SettingsModel(BaseModel):
    """Strict base class for configuration files."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class DefaultSettings(SettingsModel):
    project_name: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    log_level: str = Field(pattern=r"^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    flow_idle_timeout_seconds: int = Field(gt=0)
    temporal_windows_seconds: tuple[int, ...] = Field(min_length=1)
    flow_active_timeout_seconds: int = Field(default=120, gt=0)
    max_active_flows: int = Field(default=50_000, gt=0)
    max_temporal_events: int = Field(default=200_000, gt=0)
    max_alerts: int = Field(default=1000, gt=0)
    snapshot_interval_seconds: float = Field(default=1.0, gt=0)
    snapshot_min_packets: int = Field(default=2, ge=2)
    inference_batch_size: int = Field(default=32, gt=0)
    inference_batch_timeout_ms: int = Field(default=50, gt=0)

    @model_validator(mode="after")
    def validate_windows(self) -> DefaultSettings:
        if any(window <= 0 for window in self.temporal_windows_seconds):
            raise ValueError("temporal windows must be positive")
        if tuple(sorted(set(self.temporal_windows_seconds))) != self.temporal_windows_seconds:
            raise ValueError("temporal windows must be unique and sorted")
        return self


class ReplaySettings(SettingsModel):
    capture_root: Path
    max_capture_size_bytes: int = Field(default=2_147_483_648, gt=0)
    mode: ReplayMode
    speed_multiplier: float = Field(gt=0)
    loop: bool = False
    telemetry_interval_ms: int = Field(default=250, ge=100, le=1000)
    benchmark_telemetry_interval_ms: int = Field(default=1000, ge=250)


class EvidenceContractSettings(SettingsModel):
    required_capabilities: tuple[str, ...] = ()
    any_capabilities: tuple[str, ...] = ()
    required_evidence: tuple[str, ...] = ()
    minimum_evidence: dict[str, float] = Field(default_factory=dict)
    required_true: tuple[str, ...] = ()
    prohibited_claims: tuple[str, ...] = ()


class EvidenceSettings(SettingsModel):
    policy_version: str = Field(default="evidence.v1", min_length=1)
    unknown_min_confidence: float = Field(default=0.50, ge=0, le=1)
    requirements: dict[str, EvidenceContractSettings] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_capability_names(self) -> EvidenceSettings:
        allowed = {
            "has_packet_timestamps",
            "has_packet_sizes",
            "has_directionality",
            "has_tcp_flags",
            "has_dns_query_name",
            "has_dns_query_type",
            "has_tls_metadata",
            "has_tls_fingerprint",
            "has_quic_metadata",
            "has_bidirectional_stats",
        }
        for outcome, contract in self.requirements.items():
            unknown = (
                set(contract.required_capabilities) | set(contract.any_capabilities)
            ) - allowed
            if unknown:
                raise ValueError(f"{outcome} contains unknown capabilities: {sorted(unknown)}")
        return self


class SeveritySettings(SettingsModel):
    policy_version: str = Field(default="severity.v1", min_length=1)
    rules: dict[str, str] = Field(default_factory=dict)


class ModelVariant(SettingsModel):
    enabled: bool = False
    trusted: bool = False
    artifact_path: Path | None = None

    @model_validator(mode="after")
    def validate_trust_boundary(self) -> ModelVariant:
        if self.trusted and (not self.enabled or self.artifact_path is None):
            raise ValueError("a model variant cannot be trusted without an enabled artifact")
        return self


class ModelEntry(SettingsModel):
    enabled: bool
    trusted: bool = False
    schema_version: str = Field(min_length=1)
    artifact_path: Path | None = None
    calibrator_path: Path | None = None
    thresholds_path: Path | None = None
    variants: dict[str, ModelVariant] = Field(default_factory=dict)


class ModelsSettings(SettingsModel):
    models: dict[FeatureFamily, ModelEntry]

    @model_validator(mode="after")
    def validate_model_families(self) -> ModelsSettings:
        expected = set(FeatureFamily)
        if set(self.models) != expected:
            missing = sorted(family.value for family in expected - set(self.models))
            extra = sorted(str(family) for family in set(self.models) - expected)
            raise ValueError(f"models must define every family; missing={missing}, extra={extra}")
        for family, entry in self.models.items():
            expected_schema = f"{family.value}.v1"
            if entry.schema_version != expected_schema:
                raise ValueError(f"{family.value} model requires schema {expected_schema}")
            if entry.trusted and (not entry.enabled or entry.artifact_path is None):
                raise ValueError(
                    f"{family.value} cannot be trusted unless it is enabled with an artifact path"
                )
            for name in entry.variants:
                if not name or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789_" for character in name):
                    raise ValueError(f"invalid {family.value} model variant name: {name!r}")
        return self


class StorageSettings(SettingsModel):
    enabled: bool = True
    backend: Literal["sqlite", "postgresql"] = "sqlite"
    database_path: Path | None = None
    postgres_dsn: str | None = None
    report_root: Path = Path("runtime/reports")
    retention_days: int = Field(default=30, gt=0)
    max_database_bytes: int = Field(default=1_073_741_824, gt=0)

    @model_validator(mode="after")
    def validate_backend(self) -> StorageSettings:
        if not self.enabled:
            return self
        if self.backend == "sqlite" and self.database_path is None:
            raise ValueError("SQLite storage requires database_path")
        if self.backend == "postgresql":
            if not self.postgres_dsn:
                raise ValueError("PostgreSQL storage requires postgres_dsn")
            parsed = urlparse(self.postgres_dsn)
            if parsed.scheme not in {"postgresql", "postgres"} or parsed.hostname not in {
                "127.0.0.1",
                "localhost",
                "::1",
            }:
                raise ValueError("controlled-pilot PostgreSQL must use a loopback-only DSN")
        return self


class RedisSettings(SettingsModel):
    enabled: bool = False
    url: str = "redis://127.0.0.1:6379/0"
    namespace: str = Field(default="custodian:pilot", pattern=r"^[a-zA-Z0-9:_-]+$")
    ttl_seconds: int = Field(default=900, ge=30, le=86_400)

    @model_validator(mode="after")
    def validate_loopback_url(self) -> RedisSettings:
        if not self.enabled:
            return self
        parsed = urlparse(self.url)
        if parsed.scheme not in {"redis", "rediss"} or parsed.hostname not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            raise ValueError("controlled-pilot Redis must use a loopback-only URL")
        return self


class ConfigBundle(SettingsModel):
    defaults: DefaultSettings
    replay: ReplaySettings
    evidence: EvidenceSettings
    severity: SeveritySettings
    models: ModelsSettings
    storage: StorageSettings
    redis: RedisSettings


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"configuration file does not exist: {path}")
    with path.open("r", encoding="utf-8") as stream:
        loaded = yaml.safe_load(stream)
    if not isinstance(loaded, dict):
        raise ValueError(f"configuration must contain a YAML mapping: {path}")
    return loaded


def _validate_file(path: Path, model: type[ConfigType]) -> ConfigType:
    return model.model_validate(_load_yaml(path))


def load_config_bundle(config_dir: str | Path) -> ConfigBundle:
    """Load and validate all prototype configuration files from one directory."""

    directory = Path(config_dir)
    models_override = os.environ.get("CUSTODIAN_MODELS_CONFIG")
    models_path = Path(models_override) if models_override else directory / "models.yaml"
    if models_override and not models_path.is_absolute():
        models_path = directory / models_path
    storage_override = os.environ.get("CUSTODIAN_STORAGE_CONFIG")
    storage_path = Path(storage_override) if storage_override else directory / "storage.yaml"
    if storage_override and not storage_path.is_absolute():
        storage_path = directory / storage_path
    redis_override = os.environ.get("CUSTODIAN_REDIS_CONFIG")
    redis_path = Path(redis_override) if redis_override else directory / "redis.yaml"
    if redis_override and not redis_path.is_absolute():
        redis_path = directory / redis_path
    storage_data = _load_yaml(storage_path)
    if os.environ.get("CUSTODIAN_POSTGRES_DSN"):
        storage_data["postgres_dsn"] = os.environ["CUSTODIAN_POSTGRES_DSN"]
    redis_data = _load_yaml(redis_path)
    if os.environ.get("CUSTODIAN_REDIS_URL"):
        redis_data["url"] = os.environ["CUSTODIAN_REDIS_URL"]
    bundle = ConfigBundle(
        defaults=_validate_file(directory / "default.yaml", DefaultSettings),
        replay=_validate_file(directory / "replay.yaml", ReplaySettings),
        evidence=_validate_file(directory / "evidence.yaml", EvidenceSettings),
        severity=_validate_file(directory / "severity.yaml", SeveritySettings),
        models=_validate_file(models_path, ModelsSettings),
        storage=StorageSettings.model_validate(storage_data),
        redis=RedisSettings.model_validate(redis_data),
    )
    root = directory.resolve().parent

    def resolved(path):
        return (root / path).resolve() if path is not None and not path.is_absolute() else path

    entries = {
        family: entry.model_copy(
            update={
                "artifact_path": resolved(entry.artifact_path),
                "calibrator_path": resolved(entry.calibrator_path),
                "thresholds_path": resolved(entry.thresholds_path),
                "variants": {
                    name: variant.model_copy(
                        update={"artifact_path": resolved(variant.artifact_path)}
                    )
                    for name, variant in entry.variants.items()
                },
            }
        )
        for family, entry in bundle.models.models.items()
    }
    return bundle.model_copy(
        update={
            "replay": bundle.replay.model_copy(
                update={"capture_root": resolved(bundle.replay.capture_root)}
            ),
            "models": bundle.models.model_copy(update={"models": entries}),
            "storage": bundle.storage.model_copy(
                update={
                    "database_path": resolved(bundle.storage.database_path),
                    "report_root": resolved(bundle.storage.report_root),
                }
            ),
        }
    )
