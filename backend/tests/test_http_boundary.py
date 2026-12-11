"""Regression cases for A05, A07, A08; no production test-only routes."""

import json
import logging
import re

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app

ORIGIN = 'http://localhost:3000'
SECRET = 'private-regression-marker'
LOGGER = 'uvicorn.error.sales_insight'


@pytest.fixture
def app():
    return create_app(Settings((ORIGIN,)))


def check_metadata(response):
    request_id = response.headers['x-request-id']
    assert re.fullmatch(r'[0-9a-f]{32}', request_id)
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-content-type-options'] == 'nosniff'
    return request_id


@pytest.mark.parametrize('status,header,value,code', [
    (401, 'wWw-Authenticate', 'Bearer', 'UNAUTHENTICATED'),
    (405, 'aLlOw', 'GET', 'METHOD_NOT_ALLOWED'),
    (429, 'rEtRy-After', '60', 'RATE_LIMITED'),
    (503, 'Retry-After', '120', 'SERVICE_UNAVAILABLE'),
])
def test_protocol_headers_are_status_specific(app, status, header, value, code):
    @app.get('/test')
    def fail():
        raise HTTPException(status, detail=SECRET, headers={
            header: value, 'X-Debug': SECRET, 'Set-Cookie': SECRET,
            'Content-Length': '99999', 'Content-Type': 'text/plain',
            'X-Request-ID': SECRET,
        })
    response = TestClient(app).get('/test', headers={'Origin': ORIGIN})
    assert response.status_code == status
    assert response.headers[header] == value
    assert response.headers['content-type'].startswith('application/json')
    assert 'x-debug' not in response.headers and 'set-cookie' not in response.headers
    assert SECRET not in response.text and SECRET not in str(response.headers)
    assert response.json()['error']['code'] == code
    assert response.json()['error']['request_id'] == check_metadata(response)
    assert response.headers['access-control-allow-origin'] == ORIGIN


def test_unrelated_headers_not_forwarded(app):
    @app.get('/test')
    def fail():
        raise HTTPException(400, headers={'WWW-Authenticate': 'Bearer', 'Retry-After': '60', 'Allow': 'GET'})
    response = TestClient(app).get('/test')
    assert response.status_code == 400
    for header in ('www-authenticate', 'retry-after', 'allow'):
        assert header not in response.headers


@pytest.mark.parametrize('status,code', [(403, 'FORBIDDEN'), (409, 'CONFLICT'), (410, 'GONE'), (413, 'PAYLOAD_TOO_LARGE')])
def test_error_mapping(app, status, code):
    @app.get('/test')
    def fail():
        raise HTTPException(status, detail=SECRET)
    response = TestClient(app).get('/test')
    assert response.status_code == status
    assert response.json()['error']['code'] == code
    assert SECRET not in response.text


@pytest.mark.parametrize('origin,method,status,allow', [
    (ORIGIN, 'GET', 200, True),
    (ORIGIN, 'POST', 400, True),
    ('https://evil.invalid', 'GET', 400, False),
])
def test_preflight_metadata(app, origin, method, status, allow):
    response = TestClient(app).options('/health', headers={
        'Origin': origin, 'Access-Control-Request-Method': method,
        'X-Request-ID': SECRET,
    })
    assert response.status_code == status
    assert ('access-control-allow-origin' in response.headers) == allow
    assert 'access-control-allow-credentials' not in response.headers
    assert SECRET not in str(response.headers)
    check_metadata(response)
    # CORS framework protocol preflight responses are intentionally not API JSON.
    assert response.headers['content-type'].startswith('text/plain')


def test_authorization_preflight_not_enabled_yet(app):
    response = TestClient(app).options('/health', headers={
        'Origin': ORIGIN, 'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'Authorization',
    })
    assert response.status_code == 400
    check_metadata(response)


@pytest.mark.parametrize('origin', [ORIGIN, 'https://evil.invalid'])
def test_unhandled_exception_is_sanitized_with_correlation(app, caplog, origin):
    @app.get('/test/{private}')
    def fail(private: str):
        raise RuntimeError(private)
    with caplog.at_level(logging.INFO, logger=LOGGER):
        response = TestClient(app).get(f'/test/{SECRET}?token={SECRET}', headers={
            'Origin': origin, 'Authorization': f'Bearer {SECRET}', 'X-Request-ID': SECRET,
        })
    assert response.status_code == 500
    assert response.json()['error']['code'] == 'INTERNAL_ERROR'
    request_id = check_metadata(response)
    assert response.json()['error']['request_id'] == request_id
    assert (response.headers.get('access-control-allow-origin') == ORIGIN) == (origin == ORIGIN)
    assert SECRET not in response.text and SECRET not in caplog.text
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == LOGGER]
    assert len(records) == 1
    event = records[0]
    assert set(event) == {'event', 'request_id', 'status', 'duration_ms'}
    assert event['event'] == 'http_internal_error' and event['request_id'] == request_id
    assert event['status'] == 500 and event['duration_ms'] >= 0


def test_success_log_and_request_id_exposure(app, caplog):
    with caplog.at_level(logging.INFO, logger=LOGGER):
        response = TestClient(app).get(f'/health?token={SECRET}', headers={'Origin': ORIGIN})
    request_id = check_metadata(response)
    assert 'x-request-id' in response.headers['access-control-expose-headers'].lower()
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == LOGGER]
    assert len(records) == 1
    assert records[0]['status'] == 200 and records[0]['request_id'] == request_id
    assert SECRET not in caplog.text


def test_validation_details_not_reflected(app):
    @app.get('/test')
    def validate(count: int):
        return count
    response = TestClient(app).get(f'/test?count={SECRET}', headers={'Origin': ORIGIN})
    assert response.status_code == 422
    assert response.json()['error']['details'] == []
    assert SECRET not in response.text
    assert response.json()['error']['request_id'] == check_metadata(response)


@pytest.mark.parametrize('origins', [(), ('*',), ('http://localhost:0',), ('http://localhost:3000/path',), ('https://evil.invalid',), ('http://localhost:3000',)*9])
def test_direct_settings_cannot_bypass_origin_validation(origins):
    with pytest.raises(ValueError):
        Settings(origins)
