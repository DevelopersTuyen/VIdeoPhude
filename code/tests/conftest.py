"""Tests explicitly control connectivity instead of depending on the developer's Internet."""

import pytest

from video_ai_studio.services import connectivity


@pytest.fixture(autouse=True)
def controlled_connectivity(monkeypatch):
    monkeypatch.setattr(connectivity, "_policy", connectivity.NetworkPolicy("online"))
