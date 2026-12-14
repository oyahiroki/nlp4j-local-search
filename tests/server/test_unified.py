"""Unified HTTP application tests — no Java or model weights required.

Run with normal dependencies installed: pytest tests/server/test_unified.py
The fake engine follows the actual SearchEngine public interface.
"""
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import json
import threading
import time

import pytest
pytest.importorskip('fastapi')
pytest.importorskip('httpx')
pytest.importorskip('multipart')
from fastapi.testclient import TestClient
from nlp4j_local_search.result import SearchResult
from nlp4j_local_search.date_histogram import DateHistogramBucket
from nlp4j_local_search.server.app import create_app
from nlp4j_local_search.server.service import ServerConfig
from nlp4j_local_search.runtime import EngineConfig, create_engine


class FakeEngine:
    lang = 'ja'
    auto_analyze = True
    embedding = None

    def __init__(self):
        self.docs = [{'id': '1', 'body': 'Kyoto', 'category_s': 'city', 'date_dt': '2026-01-01T00:00:00'}]
        self.closed = False
        self.commits = 0

    def add_json(self, doc):
        if isinstance(doc, str): doc = json.loads(doc)
        self.docs.append(doc)

    def commit(self): self.commits += 1
    def close(self): self.closed = True
    def fields(self): return list(dict.fromkeys(k for d in self.docs for k in d))
    def field_kind(self, field):
        if field not in self.fields(): return None
        return 'KEYWORD' if field.endswith('_s') else 'DATE' if field.endswith('_dt') else 'TEXT'
    def field_info(self, field):
        kind = self.field_kind(field)
        return SimpleNamespace(name=field,type=kind,dimension=None,similarity=None,model=None) if kind else None
    def aggregatable_fields(self): return [f for f in self.fields() if self.field_kind(f) == 'KEYWORD']
    def matched(self, query=None, filters=None):
        return [d for d in self.docs if (not query or query == '*:*' or query in d['body']) and all(d.get(k)==v for k,v in (filters or {}).items())]
    def count(self, query=None, *, filters=None): return len(self.matched(query, filters))
    def search(self, query, limit=10, *, filters=None):
        return [SearchResult(d['id'],d['body'],1.0,json.dumps(d)) for d in self.matched(query,filters)[:limit]]
    def aggregate(self, field, *, size=20, query=None, filters=None):
        from collections import Counter
        counts = Counter(d[field] for d in self.matched(query,filters) if field in d)
        return {'aggregations':{field:{'buckets':[{'key':k,'doc_count':v} for k,v in counts.most_common(size)]}}}
    def date_histogram(self, field, interval, *, query=None, filters=None):
        return [DateHistogramBucket('2026-01',self.count(query,filters=filters))]


@pytest.fixture
def client_engine():
    engine = FakeEngine()
    with TestClient(create_app(ServerConfig(index_name='demo'), webui=True, engine=engine)) as client:
        yield client, engine


def test_root_assets_info(client_engine):
    client, engine = client_engine
    assert 'Search documents' in client.get('/').text
    assert client.get('/ui').status_code == 200
    for path in ('bootstrap.min.css','nlp4j.css','favicon.png','favicon.ico','app.js'):
        assert client.get('/static/'+path).status_code == 200
    assert client.get('/api/v1/info').json()['index'] == 'demo'
    assert client.get('/api/v1/health').json()['status'] == 'ok'
    assert client.get('/docs').status_code == 200
    assert client.get('/api/v1/cluster').json()['name'] == 'nlp4j-local-search'


def test_upload_is_visible_to_all_apis(client_engine):
    client, engine = client_engine
    res = client.post('/api/v1/upload', files={'file': ('report.jsonl', b'{"body":"Tokyo"}\n', 'application/json')})
    assert res.status_code == 200, res.text
    assert res.json()['status'] == 'indexed', res.json()
    assert engine.docs[-1]['file_name_s'] == 'report.jsonl'
    assert engine.docs[-1]['file_path_s'] == 'upload://report.jsonl'
    assert engine.commits == 1
    assert client.get('/api/v1/count').json()['count'] == 2
    assert client.get('/api/count').json()['count'] == 2
    assert client.get('/demo/_count').json()['count'] == 2
    hits = client.post('/api/v1/search',json={'query':'Tokyo','limit':10}).json()
    assert hits['total'] == 1
    assert hits['results'][0]['data']['file_name_s'] == 'report.jsonl'
    legacy = client.post('/api/search',json={'query':'Tokyo'}).json()
    assert set(legacy['results'][0]) == {'id','body','score'}
    assert client.get('/demo/_search',params={'q':'Tokyo'}).json()['hits']['total']['value'] == 1


@pytest.mark.parametrize('endpoint', ['/api/v1/upload', '/api/upload'])
def test_upload_jsonl_maps_fields(client_engine, endpoint):
    client, engine = client_engine
    records = [
        {'id':'complaint-1', 'body':'Brake failure', 'maker_s':'Toyota', 'year_i':2025},
        {'id':'complaint-2', 'body':'Engine stalls', 'maker_s':'Honda', 'year_i':2024},
    ]
    payload = '\n'.join(json.dumps(r) for r in records).encode('utf-8')
    res = client.post(endpoint, files={'file': ('complaints.jsonl', payload, 'application/json')})
    assert res.json()['status'] == 'indexed', res.text
    assert res.json()['pages_indexed'] == 2
    assert engine.docs[-2]['body'] == 'Brake failure'
    assert engine.docs[-2]['id'] == 'complaint-1'
    assert {'name':'maker_s','type':'KEYWORD'} in client.get('/api/v1/fields').json()['fields']
    hits = client.post('/api/v1/search', json={'filters': {'maker_s':'Toyota'}}).json()
    assert hits['total'] == 1
    assert hits['results'][0]['data']['year_i'] == 2025
    assert client.get('/api/v1/aggregate/maker_s').json()['buckets'] == [
        {'key':'Toyota','doc_count':1}, {'key':'Honda','doc_count':1}]


def test_filter_and_pagination(client_engine):
    client, engine = client_engine
    engine.add_json({'id':'2','body':'Tokyo','category_s':'city'})
    engine.add_json({'id':'3','body':'Python','category_s':'language'})
    res=client.post('/api/v1/search',json={'query':'','limit':1,'offset':1,'filters':{'category_s':'city'}}).json()
    assert res['total']==2 and res['results'][0]['id']=='2'
    assert client.post('/api/v1/search',json={'limit':101}).status_code==422
    assert client.post('/api/v1/search',json={'offset':9999,'limit':2}).status_code==400
    assert client.post('/api/v1/search',json={'filters':{'body':'x'}}).status_code==400
    assert client.post('/api/v1/search',json={'mode':'semantic','query':'Kyoto'}).status_code==400
    assert client.post('/api/search',json={'query':''}).status_code==400


def test_aggregations_and_field_schema(client_engine):
    client, engine = client_engine
    assert {'name':'date_dt','type':'DATE'} in client.get('/api/v1/fields').json()['fields']
    assert client.get('/api/fields').json()['fields']==[{'name':'category_s','type':'KEYWORD'}]
    res=client.post('/api/v1/aggregate',json={'field':'category_s','query':'Kyoto'}).json()
    assert res['buckets']==[{'key':'city','doc_count':1}]
    assert client.get('/api/aggregate/category_s').json()==res
    assert client.post('/api/v1/date_histogram',json={'field':'date_dt','interval':'month'}).json()['buckets'][0]['key']=='2026-01'
    assert client.post('/api/v1/aggregate',json={'field':'body'}).status_code==400


def test_upload_size_and_names(client_engine):
    client, engine = client_engine
    with patch('nlp4j_local_search.server.browser.MAX_UPLOAD_BYTES', 4):
        assert client.post('/api/upload',files={'file':('x.jsonl',b'12345')}).status_code==413
    assert client.post('/api/upload',files={'file':('x.exe',b'12345')}).status_code==400
    assert len(engine.docs)==1


def test_api_only_mode_and_borrowed_engine():
    engine=FakeEngine()
    with TestClient(create_app(engine=engine)) as client:
        assert client.get('/').json()['name']=='nlp4j-local-search'
        assert client.get('/api/v1/count').json()['count']==1
        assert client.get('/static/app.js').status_code==404
    assert not engine.closed
    with TestClient(create_app(engine=engine, own_engine=True)):
        pass
    assert engine.closed


def test_one_owned_engine_and_shutdown():
    engine=FakeEngine()
    with patch('nlp4j_local_search.server.app.SearchEngine', return_value=engine) as factory:
        with TestClient(create_app(ServerConfig(lang='ja'),webui=True)) as client:
            assert client.get('/api/count').json()['count']==1
            assert client.get('/default/_count').json()['count']==1
        factory.assert_called_once()
    assert engine.closed


def test_app_instances_have_independent_state():
    e1,e2=FakeEngine(),FakeEngine()
    e2.docs.clear()
    with TestClient(create_app(engine=e1,webui=True)) as c1, TestClient(create_app(engine=e2,webui=True)) as c2:
        assert c1.get('/api/v1/count').json()['count']==1
        assert c2.get('/api/v1/count').json()['count']==0


def test_runtime_configuration_and_failed_load():
    factory=MagicMock()
    config=EngineConfig(lang='en',auto_analyze=True,data_path='data.jsonl',jvm_args=['-Xmx8g'])
    create_engine(config,factory=factory)
    factory.assert_called_once_with('en',auto_analyze=True,jvm_args=['-Xmx8g'],embedding=False)
    factory.return_value.data.assert_called_once_with('data.jsonl')
    factory.return_value.data.return_value.load.side_effect=ValueError('bad data')
    with pytest.raises(ValueError): create_engine(config,factory=factory)
    factory.return_value.close.assert_called_once()
    with pytest.raises(ValueError): create_engine(EngineConfig(data_path='a',index_dir='b'),factory=factory)


def test_cli_dispatch_and_defaults(capsys):
    from nlp4j_local_search.cli.main import main
    from nlp4j_local_search.server.main import serve, main as old_api
    assert main([])==0
    assert 'serve' in capsys.readouterr().out
    assert main(['--version'])==0
    with patch('nlp4j_local_search.cli.search.main.main', return_value=0) as shell:
        main(['--lang','ja']);shell.assert_called_once_with(['--lang','ja'])
    with patch('nlp4j_local_search.server.main.launch',return_value=0) as launch:
        serve([]); args=launch.call_args.args[0]
        assert args.default_port==9200 and not args.auto_analyze and args.lang=='ja'
        serve([],legacy_web=True); args=launch.call_args.args[0]
        assert args.default_port==8080 and args.auto_analyze
        old_api(['api','--lang','en']);assert launch.call_args.kwargs['webui'] is False
