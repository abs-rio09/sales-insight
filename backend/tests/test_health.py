import pytest
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.config import Settings

@pytest.fixture
def client():
    return TestClient(create_app(Settings(('http://localhost:3000',))))

def test_health(client):
    r=client.get('/health'); assert r.status_code==200 and r.json()=={'status':'ok'}
    assert r.headers['cache-control']=='no-store' and r.headers['x-content-type-options']=='nosniff'
    assert len(r.headers['x-request-id'])==32

def test_ready_fail_closed(client):
    r=client.get('/ready'); assert r.status_code==503 and r.json()['error']['code']=='NOT_READY'
    assert r.json()['error']['request_id']==r.headers['x-request-id']

def test_unique_requests(client):
    assert client.get('/health').headers['x-request-id']!=client.get('/health').headers['x-request-id']

@pytest.mark.parametrize('path',['/docs','/openapi.json','/v1/sales','/sensitive-example'])
def test_no_domain_routes(client,path):
    r=client.get(path); assert r.status_code==404 and path not in r.text

def test_method(client):
    r=client.post('/health',json={'text':'sensitive-example'}); assert r.status_code==405
    assert 'sensitive-example' not in r.text and r.headers['allow']=='GET'

def test_cors(client):
    r=client.get('/health',headers={'Origin':'http://localhost:3000'}); assert r.headers['access-control-allow-origin']=='http://localhost:3000'
    assert 'access-control-allow-credentials' not in r.headers
    r=client.get('/health',headers={'Origin':'https://example.invalid'}); assert 'access-control-allow-origin' not in r.headers
    r=client.options('/health',headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'POST'}); assert r.status_code==400

def test_sanitized_internal_error():
    app=create_app(Settings(('http://localhost:3000',)))
    @app.get('/failure')
    def fail(): raise RuntimeError('private-debug-detail')
    r=TestClient(app).get('/failure'); assert r.status_code==500 and 'private-debug-detail' not in r.text

@pytest.mark.parametrize('origin',['*','https://public.example','http://localhost:3000/path','http://localhost:3000?','http://localhost:3000@evil.example','http://localhost','http://localhost:99999',''])
def test_invalid_configuration(monkeypatch,origin):
    monkeypatch.setenv('SI_ALLOWED_ORIGINS',origin)
    with pytest.raises(ValueError): Settings.from_env()
