"""第7回 simplechat の Lambda（simplechat/lambda/index.py）を、AWS に接続せずに確かめるテスト。

boto3 を偽物に差し替え、Bedrock の応答も偽物で返す。AWS のアカウントも料金も使わない。
確かめるのは、Lambda が組み立てて Bedrock に渡すリクエストと、API Gateway に返す応答の形。
"""
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

INDEX_PY = Path(__file__).resolve().parents[1] / "simplechat" / "lambda" / "index.py"
ARN = "arn:aws:lambda:us-east-1:000000000000:function:simplechat-chat"


class FakeClientError(Exception):
    def __init__(self, response, operation_name="InvokeModel"):
        super().__init__(response.get("Error", {}).get("Message", ""))
        self.response = response


class FakeBedrock:
    def __init__(self, text="こんにちは", error=None):
        self.calls = []
        self.text = text
        self.error = error

    def invoke_model(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        body = {
            "output": {"message": {"role": "assistant", "content": [{"text": self.text}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 12, "outputTokens": 8, "totalTokens": 20},
        }

        class Body:
            def read(self_inner):
                return json.dumps(body).encode()

        return {"body": Body()}


@pytest.fixture
def lambda_module(monkeypatch):
    # 読み込みのたびにソースから読み直し、古い .pyc を使わない
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    fake = FakeBedrock()
    boto3 = types.ModuleType("boto3")
    boto3.client = lambda *args, **kwargs: fake
    botocore = types.ModuleType("botocore")
    config = types.ModuleType("botocore.config")
    config.Config = lambda **kwargs: None
    exceptions = types.ModuleType("botocore.exceptions")
    exceptions.ClientError = FakeClientError
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setitem(sys.modules, "botocore", botocore)
    monkeypatch.setitem(sys.modules, "botocore.config", config)
    monkeypatch.setitem(sys.modules, "botocore.exceptions", exceptions)
    spec = importlib.util.spec_from_file_location("simplechat_index", INDEX_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.fake_bedrock = fake
    return module


class Context:
    invoked_function_arn = ARN


def event(body):
    return {"body": json.dumps(body)}


def test_chat_success_builds_nova_request(lambda_module):
    result = lambda_module.lambda_handler(event({"message": "こんにちは"}), Context())
    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["success"] is True
    assert body["response"] == "こんにちは"
    assert body["conversationHistory"][-1] == {"role": "assistant", "content": "こんにちは"}

    call = lambda_module.fake_bedrock.calls[0]
    assert call["modelId"] == "us.amazon.nova-lite-v1:0"
    payload = json.loads(call["body"])
    assert payload["messages"] == [{"role": "user", "content": [{"text": "こんにちは"}]}]
    assert payload["inferenceConfig"]["maxTokens"] == 512
    assert payload["inferenceConfig"]["temperature"] == 0.7


def test_model_id_comes_from_environment(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setenv("MODEL_ID", "us.amazon.nova-micro-v1:0")
    # 環境変数は import 時に読まれるので、読み込み直して確かめる
    boto3 = types.ModuleType("boto3")
    boto3.client = lambda *a, **k: FakeBedrock()
    config = types.ModuleType("botocore.config")
    config.Config = lambda **kwargs: None
    exceptions = types.ModuleType("botocore.exceptions")
    exceptions.ClientError = FakeClientError
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setitem(sys.modules, "botocore", types.ModuleType("botocore"))
    monkeypatch.setitem(sys.modules, "botocore.config", config)
    monkeypatch.setitem(sys.modules, "botocore.exceptions", exceptions)
    spec = importlib.util.spec_from_file_location("simplechat_index_micro", INDEX_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.MODEL_ID == "us.amazon.nova-micro-v1:0"


def test_history_is_kept_and_starts_with_user(lambda_module):
    history = [
        {"role": "assistant", "content": "先頭が assistant の発言"},
        {"role": "user", "content": "前の質問"},
        {"role": "assistant", "content": "前の回答"},
    ]
    result = lambda_module.lambda_handler(
        event({"message": "続きの質問", "conversationHistory": history}), Context()
    )
    assert result["statusCode"] == 200
    payload = json.loads(lambda_module.fake_bedrock.calls[0]["body"])
    roles = [m["role"] for m in payload["messages"]]
    assert roles == ["user", "assistant", "user"]


@pytest.mark.parametrize(
    "bad_event",
    [
        {"body": "json ではない"},
        event({"message": ""}),
        event({"message": 1}),
        event({"message": "x", "conversationHistory": "list ではない"}),
        event({"message": "x", "conversationHistory": [{"role": "system", "content": "x"}]}),
    ],
)
def test_bad_request_returns_400_without_calling_bedrock(lambda_module, bad_event):
    result = lambda_module.lambda_handler(bad_event, Context())
    assert result["statusCode"] == 400
    assert json.loads(result["body"])["success"] is False
    assert lambda_module.fake_bedrock.calls == []


def test_unexpected_error_hides_details(lambda_module):
    lambda_module.fake_bedrock.error = RuntimeError("arn:aws:iam::000000000000:role/secret")
    result = lambda_module.lambda_handler(event({"message": "こんにちは"}), Context())
    assert result["statusCode"] == 500
    assert json.loads(result["body"])["error"] == "Internal server error"


def test_cors_headers_are_returned(lambda_module):
    result = lambda_module.lambda_handler(event({"message": "こんにちは"}), Context())
    assert result["headers"]["Access-Control-Allow-Methods"] == "OPTIONS,POST"
