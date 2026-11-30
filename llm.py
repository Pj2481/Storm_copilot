"""Optional OpenAI calls with a hard wall-clock deadline and no retries."""
import json
import os
import queue
import threading

CALL_TIMEOUT = 8.0


def request_json(prompt, fallback, validate):
    if not os.getenv('OPENAI_API_KEY'):
        return fallback
    result = queue.Queue(maxsize=1)

    def call():
        try:
            from openai import OpenAI
            client = OpenAI(timeout=7.5, max_retries=0)
            response = client.chat.completions.create(
                model=os.getenv('OPENAI_MODEL', 'gpt-4o-mini'),
                response_format={'type': 'json_object'},
                messages=[{'role': 'system', 'content': 'Return only the requested JSON. This is a fictional disaster simulation, not emergency advice.'},
                          {'role': 'user', 'content': prompt}],
            )
            value = json.loads(response.choices[0].message.content)
            result.put(value if validate(value) else fallback)
        except Exception:
            result.put(fallback)

    threading.Thread(target=call, daemon=True).start()
    try:
        return result.get(timeout=CALL_TIMEOUT)
    except queue.Empty:
        return fallback
