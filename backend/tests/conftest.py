import pytest

from app.config import Settings
from app.db.models import Base
from app.db.seed import seed_hubs
from app.db.session import make_engine, make_session_factory


@pytest.fixture
def session():
    engine = make_engine("sqlite://")  # in-memory
    Base.metadata.create_all(engine)
    s = make_session_factory(engine)()
    seed_hubs(s)
    yield s
    s.close()


@pytest.fixture(autouse=True)
def _isolate_settings_from_dotenv(monkeypatch):
    """Tests must not pick up the developer's real .env (keys, model names)."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
