"""Structured JSONL file indexing tests (no JVM required)."""
import gzip
import json
from unittest.mock import MagicMock

import pytest

from nlp4j_local_search.file_indexer import FileIndexer


def write_jsonl(tmp_path, records, compressed=False):
    path = tmp_path / ('complaints.jsonl.gz' if compressed else 'complaints.jsonl')
    data = '\n\n'.join(json.dumps(r, ensure_ascii=False) for r in records) + '\n'
    if compressed:
        with gzip.open(path, 'wt', encoding='utf-8') as f:
            f.write(data)
    else:
        path.write_text(data, encoding='utf-8')
    return path


@pytest.mark.parametrize('compressed', [False, True])
def test_jsonl_fields_and_metadata(tmp_path, compressed):
    records = [
        {'id': 'complaint-1', 'body': 'Brake failure', 'maker_s': 'Toyota',
         'date_dt': '2025-02-01', 'year_i': 2025, 'tags_ss': ['brake', 'safety']},
        {'maker_s': 'Honda', 'text_en': 'Engine stalls', 'year_i': 2024},
    ]
    path = write_jsonl(tmp_path, records, compressed)
    engine = MagicMock(embedding=None)
    result = FileIndexer().index_file(path, engine, source_name=path.name)
    assert result.success, result.error
    assert result.pages_indexed == 2
    docs = [call.args[0] for call in engine.add_json.call_args_list]
    assert len(docs) == 2
    for original, doc in zip(records, docs):
        assert all(doc[k] == v for k, v in original.items())
        assert doc['file_name_s'] == path.name
        assert doc['file_path_s'] == 'upload://' + path.name
        assert doc['page_total_i'] == 2
    assert docs[1]['id'] == docs[1]['file_md5_s'] + '_0002'
    assert docs[1]['page_number_i'] == 2
    assert 'body' not in docs[1]
    engine.commit.assert_called_once()


def test_original_fields_win(tmp_path):
    path = write_jsonl(tmp_path, [{'id': 123, 'body': 'test', 'file_name_s': 'source.csv'}])
    engine = MagicMock(embedding=None)
    result = FileIndexer().index_file(path, engine)
    assert result.success, result.error
    doc = engine.add_json.call_args.args[0]
    assert doc['id'] == 123
    assert doc['file_name_s'] == 'source.csv'


@pytest.mark.parametrize('bad_line, error', [('not json', 'Invalid JSONL'), ('[]', 'must be a JSON object')])
def test_invalid_jsonl(tmp_path, bad_line, error):
    path = tmp_path / 'bad.jsonl'
    path.write_text('\n' + bad_line + '\n', encoding='utf-8')
    engine = MagicMock(embedding=None)
    result = FileIndexer().index_file(path, engine)
    assert not result.success
    assert error in result.error and 'line 2' in result.error
    engine.add_json.assert_not_called()
    engine.commit.assert_not_called()


def test_jsonl_embedding_one_document_per_record(tmp_path):
    path = write_jsonl(tmp_path, [
        {'id': '1', 'body': 'A.\n\nB.', 'maker_s': 'Toyota'},
        {'id': '2', 'text_en': 'Engine', 'vector': [0.3, 0.4]},
        {'id': '3', 'maker_s': 'Honda'},
    ])
    engine = MagicMock()
    engine.embedding.dimension = 2
    engine.embedding.embed_documents.return_value = [[0.1, 0.2]]
    result = FileIndexer().index_file(path, engine)
    assert result.success, result.error
    docs = [call.args[0] for call in engine.add_json.call_args_list]
    assert len(docs) == result.pages_indexed == 3
    assert docs[0]['vector'] == [0.1, 0.2]
    assert docs[1]['vector'] == [0.3, 0.4]
    assert 'vector' not in docs[2]
    engine.embedding.embed_documents.assert_called_once_with(['A.\n\nB.'])


@pytest.mark.parametrize('name, contents', [('data.csv', 'maker_s\nToyota\n'), ('data.json', '{"maker_s":"Toyota"}')])
def test_other_data_formats_unchanged(tmp_path, name, contents):
    path = tmp_path / name
    path.write_text(contents, encoding='utf-8')
    engine = MagicMock(embedding=None)
    result = FileIndexer().index_file(path, engine)
    assert result.success, result.error
    doc = engine.add_json.call_args.args[0]
    assert json.loads(doc['body']) == {'maker_s': 'Toyota'}
    assert 'maker_s' not in doc
