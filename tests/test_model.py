import logging
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from policy_qa import web
from policy_qa.evals import run as run_eval
from policy_qa.evals.metrics import EvaluationError
from policy_qa.model import Mode, ModelSettingError, cost, make_client, mode

ROOT = Path(__file__).parents[1]
CORPUS = ROOT / "corpus/placeholder"


def test_fake_is_the_default_even_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert make_client().api_key == "fake-key"


def test_real_needs_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLICY_QA_MODEL", "real")
    with pytest.raises(ModelSettingError, match="ANTHROPIC_API_KEY"):
        make_client()


def test_auto_is_real_only_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLICY_QA_MODEL", "auto")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert mode() is Mode.SEARCH
    assert make_client().api_key == "fake-key"
    monkeypatch.setenv("ANTHROPIC_API_KEY", " ")
    assert mode() is Mode.SEARCH
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert mode() is Mode.REAL


def test_unclear_setting_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLICY_QA_MODEL", "Real ")
    with pytest.raises(ModelSettingError, match="fake, real or auto"):
        make_client()


def test_real_client_goes_only_to_anthropic_and_never_logs_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POLICY_QA_MODEL", "real")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://elsewhere.example")
    logging.getLogger("anthropic").setLevel(logging.DEBUG)
    client = make_client()
    assert client.api_key == "sk-test"
    assert client.base_url.host == "api.anthropic.com"
    assert not logging.getLogger("anthropic").isEnabledFor(logging.INFO)


def test_page_says_where_questions_go_once_the_model_is_real(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CORPUS_DIR", str(CORPUS))
    monkeypatch.setenv("POLICY_QA_MODEL", "real")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    page = TestClient(web.app_from_environment()).get("/").text
    assert web.NOTICES[Mode.REAL] in page
    assert web.NOTICES[Mode.FAKE] not in page


def test_cost() -> None:
    assert cost(1_000_000, 1_000_000) == pytest.approx(0.60)


def test_paid_run_needs_a_spending_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLICY_QA_MODEL", "real")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    shutil.copy(ROOT / "eval/placeholder/dev.csv", tmp_path / "dev.csv")
    with pytest.raises(EvaluationError, match="costs real money"):
        run_eval.run_file(tmp_path / "dev.csv", "x", CORPUS, tmp_path / "runs", max_cost=0.001)
    assert not (tmp_path / "runs").exists()
