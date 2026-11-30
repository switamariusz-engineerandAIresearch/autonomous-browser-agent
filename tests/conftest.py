import pytest

from browser_agent.server import DocsServer, fixture_root


@pytest.fixture()
def site():
    server = DocsServer(fixture_root())
    try:
        yield server
    finally:
        server.stop()
