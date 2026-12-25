from enum import StrEnum

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthType(StrEnum):
    SQL = "sql"
    WINDOWS = "windows"
    AAD_PASSWORD = "aad_password"
    AAD_INTERACTIVE = "aad_interactive"
    AAD_SP = "aad_sp"    # user = client id, password = secret
    AAD_MSI = "aad_msi"


AAD = {
    AuthType.AAD_PASSWORD: "ActiveDirectoryPassword",
    AuthType.AAD_INTERACTIVE: "ActiveDirectoryInteractive",
    AuthType.AAD_SP: "ActiveDirectoryServicePrincipal",
    AuthType.AAD_MSI: "ActiveDirectoryMsi",
}


def _esc(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


class DBConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    server: str
    database: str = "master"
    auth: AuthType = AuthType.SQL
    user: str | None = None
    password: SecretStr | None = None
    driver: str = "ODBC Driver 18 for SQL Server"
    encrypt: bool = True
    trust_cert: bool = False
    timeout: int = 30

    @model_validator(mode="after")
    def check_credentials(self):
        needs_both = {AuthType.SQL, AuthType.AAD_PASSWORD, AuthType.AAD_SP}
        if self.auth in needs_both and not (self.user and self.password):
            raise ValueError(f"auth={self.auth} needs user and password")
        return self

    def conn_str(self) -> str:
        parts = {
            "DRIVER": _esc(self.driver),
            "SERVER": _esc(self.server),
            "DATABASE": _esc(self.database),
            "Encrypt": "yes" if self.encrypt else "no",
            "TrustServerCertificate": "yes" if self.trust_cert else "no",
        }
        if self.auth == AuthType.WINDOWS:
            parts["Trusted_Connection"] = "yes"
        else:
            if self.auth in AAD:
                parts["Authentication"] = AAD[self.auth]
            if self.user:
                parts["UID"] = _esc(self.user)
            if self.password and self.auth not in {AuthType.AAD_INTERACTIVE, AuthType.AAD_MSI}:
                parts["PWD"] = _esc(self.password.get_secret_value())
        return ";".join(f"{k}={v}" for k, v in parts.items())


def load_config(name: str = "DB") -> DBConfig:
    """load_config("DWH") reads DWH_SERVER, DWH_USER, ..."""
    return DBConfig(_env_prefix=f"{name}_")