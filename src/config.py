import os
from typing import List

from pydantic import BaseModel, model_validator


class S3Config(BaseModel):
    endpoint: str
    bucket_name: str
    region: str
    enabled: bool


class DatabaseConfig(BaseModel):
    type: str = "mysql"
    enabled: bool
    container_name: str | None = None
    db_user: str | None = None
    db_path: str | None = None
    dump_filename: str | None = None
    weekdays: List[str] | None = None

    @model_validator(mode="after")
    def validate_by_type(self) -> "DatabaseConfig":
        self.type = (self.type or "mysql").lower()
        if not self.enabled:
            return self

        if self.type == "mysql":
            missing = [
                field
                for field in ("container_name", "db_user", "dump_filename")
                if not getattr(self, field)
            ]
            if missing:
                raise ValueError(
                    f"MySQL database config missing required fields: {', '.join(missing)}"
                )
        elif self.type == "sqlite":
            if not self.db_path:
                raise ValueError("SQLite database config requires 'db_path'")
            if not self.dump_filename:
                self.dump_filename = os.path.basename(self.db_path)

        return self


class TelegramConfig(BaseModel):
    enabled: bool = False
    chat_id: str


class EncryptionConfig(BaseModel):
    enabled: bool = False


class TargetConfig(BaseModel):
    path: str
    weekdays: List[str] | None = None


class BackupConfig(BaseModel):
    s3: S3Config
    databases: List[DatabaseConfig]
    telegram: TelegramConfig
    encryption: EncryptionConfig = EncryptionConfig()
    targets: List[TargetConfig]


class Config(BaseModel):
    backup: BackupConfig
