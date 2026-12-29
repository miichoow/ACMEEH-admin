"""Certificate authority resource."""

from __future__ import annotations

from typing import Any

from acmeeh_admin.resources._base import BaseResource


class CaResource(BaseResource):
    """Certificate authority checks."""

    def test_sign(self) -> dict[str, Any]:
        """Have the CA sign a throwaway certificate, to check that issuance works.

        Each call issues a real one-day certificate, which the server does not
        store and which may count against a quota of the CA.
        """
        return self._http.post(
            "/ca/test-sign", json={"confirm": True}, slow=True
        ).json()
