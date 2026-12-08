#!/usr/bin/env python3
"""Small client for OpenRouter's structured Decisions API."""
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ENDPOINT = 'https://openrouter.ai/api/alpha/decisions'
DEFAULT_MODEL = 'respan/span-02'


class OpenRouterAPIError(RuntimeError):
    """A safe-to-log OpenRouter request or response error."""


class Choice:
    """A named choice question in the OpenRouter Decisions API format."""

    def __init__(self, *, instructions, criteria):
        self.instructions = instructions
        self.criteria = criteria

    def as_dict(self):
        return {'type': 'choice', 'instructions': self.instructions, 'criteria': self.criteria}


class OpenRouterResponse:
    def __init__(self, payload):
        self.payload = payload

    def model_dump(self, mode='json'):
        return self.payload


def api_key():
    """Read the OpenRouter key from the environment or a user-only config file."""
    key = os.environ.get('OPENROUTER_API_KEY', '').strip()
    if key:
        return key
    credentials = Path.home() / '.config/openrouter/credentials.env'
    if credentials.exists():
        for line in credentials.read_text(encoding='utf-8').splitlines():
            name, separator, value = line.partition('=')
            if separator and name.strip() == 'OPENROUTER_API_KEY' and value.strip():
                return value.strip().strip('"\'')
    raise RuntimeError(
        'Set OPENROUTER_API_KEY or configure ~/.config/openrouter/credentials.env.'
    )


class OpenRouterDecisionsClient:
    def __init__(self, *, api_key, model=DEFAULT_MODEL, timeout=60):
        if not api_key:
            raise RuntimeError('OpenRouter API key is empty.')
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def system_one(self, *, state, questions):
        payload = {
            'model': self.model,
            'state': state,
            'questions': {
                name: question.as_dict() if isinstance(question, Choice) else question
                for name, question in questions.items()
            },
        }
        request = Request(
            ENDPOINT,
            data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode('utf-8')
        except HTTPError as exc:
            body = exc.read().decode('utf-8', errors='replace')
            try:
                error = json.loads(body).get('error', {}).get('message', body)
            except (AttributeError, json.JSONDecodeError):
                error = body
            message = str(error).replace(self.api_key, '[REDACTED]')[:500]
            raise OpenRouterAPIError(f'OpenRouter HTTP {exc.code}: {message}') from None
        except URLError as exc:
            raise OpenRouterAPIError(f'OpenRouter connection error: {exc.reason}') from None

        try:
            result = json.loads(body)
        except json.JSONDecodeError:
            raise OpenRouterAPIError('OpenRouter returned a non-JSON response.') from None
        if not isinstance(result, dict) or not isinstance(result.get('answers'), dict):
            raise OpenRouterAPIError('OpenRouter response is missing the structured answers object.')
        for name in questions:
            answer = result['answers'].get(name)
            if not isinstance(answer, dict) or not isinstance(answer.get('probabilities'), dict):
                raise OpenRouterAPIError(f'OpenRouter response is missing probabilities for {name}.')
            if answer.get('choice') is None or answer.get('confidence') is None:
                raise OpenRouterAPIError(f'OpenRouter response is missing choice metadata for {name}.')
        return OpenRouterResponse(result)
