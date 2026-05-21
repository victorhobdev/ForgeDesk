from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RemoteCredentialSnapshot:
    provider_name: str | None
    masked_identifier: str | None
    credential_present: bool
    credential_configured: bool
    credential_validated_remotely: bool = False
    remote_permission_validated: bool = False


@dataclass(frozen=True)
class RemoteCredential:
    snapshot: RemoteCredentialSnapshot
    secret_value: str = field(repr=False)


class RemotePrCredentialService:
    def snapshot(self) -> RemoteCredentialSnapshot:
        credential = self.resolve()
        if credential is not None:
            return credential.snapshot
        return RemoteCredentialSnapshot(
            provider_name="github",
            masked_identifier=None,
            credential_present=False,
            credential_configured=False,
        )

    def resolve(self) -> RemoteCredential | None:
        for env_name in ("GITHUB_TOKEN", "GH_TOKEN"):
            value = os.environ.get(env_name)
            if value:
                return RemoteCredential(
                    snapshot=RemoteCredentialSnapshot(
                        provider_name="github",
                        masked_identifier=f"env:{env_name}",
                        credential_present=True,
                        credential_configured=True,
                    ),
                    secret_value=value,
                )
        return None
