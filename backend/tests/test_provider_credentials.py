"""Secure parameter reads never expose provider values in exceptions."""

import traceback
from unittest.mock import Mock

import pytest

from app.content import credentials


@pytest.mark.parametrize("case", ["ok", "plain", "empty", "error"])
def test_provider_credentials(monkeypatch, case):
    client = Mock()
    secret = "example-provider-value"
    client.get_parameter.return_value = {"Parameter": {
        "Type": "String" if case == "plain" else "SecureString",
        "Value": "" if case == "empty" else secret,
    }}
    if case == "error":
        client.get_parameter.side_effect = RuntimeError(secret)
    monkeypatch.setattr(credentials, "get_parameter_client", lambda: client)
    if case == "ok":
        assert credentials.read_provider_credential("/numervia/providers/youtube") == secret
    else:
        with pytest.raises(RuntimeError) as caught:
            credentials.read_provider_credential("/numervia/providers/youtube")
        assert secret not in "".join(traceback.format_exception(caught.value))
    client.get_parameter.assert_called_once_with(
        Name="/numervia/providers/youtube", WithDecryption=True
    )
