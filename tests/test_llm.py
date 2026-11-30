import json
import sys
import time
from types import SimpleNamespace

import pytest
import llm


@pytest.mark.parametrize('mode', ['malformed', 'invalid', 'failure', 'timeout', 'valid'])
def test_llm_fallbacks(monkeypatch, mode):
    fallback = {'cached': True}
    def create(**kwargs):
        if mode == 'failure':
            raise OSError('offline')
        if mode == 'timeout':
            time.sleep(.15)
        text = '{' if mode == 'malformed' else json.dumps({'ok': mode == 'valid'})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
    class Client:
        def __init__(self, **kwargs):
            assert kwargs['timeout'] <= 8
            assert kwargs['max_retries'] == 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))
    monkeypatch.setenv('OPENAI_API_KEY', 'fake-for-local-test')
    monkeypatch.setitem(sys.modules, 'openai', SimpleNamespace(OpenAI=Client))
    assert llm.CALL_TIMEOUT == 8.0
    monkeypatch.setattr(llm, 'CALL_TIMEOUT', .04)
    start = time.monotonic()
    value = llm.request_json('test', fallback, lambda x: x.get('ok') is True)
    assert time.monotonic() - start < .14
    assert value == ({'ok': True} if mode == 'valid' else fallback)
