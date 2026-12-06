"""只测不联网的部分：链接检查和对异常响应的处理"""
import pytest
import requests

from grouping.cloud import NOT_SHARED, CloudError, _as_file, _parse_json, _read, fetch_shared_file


class FakeResponse:
    def __init__(self, status_code=200, chunks=(), json_error=False, json_data=None):
        self.status_code = status_code
        self._chunks = chunks
        self._json_error = json_error
        self._json_data = json_data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def iter_content(self, size):
        for chunk in self._chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    def json(self):
        if self._json_error:
            raise requests.exceptions.JSONDecodeError("bad", "", 0)
        return self._json_data


@pytest.mark.parametrize("link, message", [
    ("docs.google.com/spreadsheets/d/abc", "https://"),
    ("https://example.com/roster.xlsx", "只支持"),
])
def test_rejects_bad_links(link, message):
    with pytest.raises(CloudError, match=message):
        fetch_shared_file(link)


def test_html_login_page_means_not_shared():
    with pytest.raises(CloudError, match=NOT_SHARED):
        _as_file(b"<!DOCTYPE html><html>sign in</html>")


def test_detects_xlsx_and_csv():
    assert _as_file(b"PK\x03\x04rest").name == "roster.xlsx"
    assert _as_file(b"name,is_core\n").name == "roster.csv"


@pytest.mark.parametrize("response", [FakeResponse(json_error=True), FakeResponse(json_data=["x"])])
def test_unexpected_json_becomes_cloud_error(response):
    with pytest.raises(CloudError, match="看不懂"):
        _parse_json(response, "OneDrive")


def test_dropped_connection_becomes_cloud_error():
    response = FakeResponse(chunks=[b"abc", requests.exceptions.ChunkedEncodingError("reset")])
    with pytest.raises(CloudError, match="下载中断"):
        _read(response)


def test_read_joins_chunks_and_maps_status_codes():
    assert _read(FakeResponse(chunks=[b"ab", b"cd"])) == b"abcd"
    with pytest.raises(CloudError, match=NOT_SHARED):
        _read(FakeResponse(status_code=403))
