import socket

import pytest


def test_real_address_is_blocked() -> None:
    with pytest.raises(RuntimeError, match="network blocked"):
        socket.create_connection(("93.184.216.34", 80), timeout=1)
