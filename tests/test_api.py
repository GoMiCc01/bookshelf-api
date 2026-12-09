import httpx
import pytest

from bookshelf import openlibrary

FAKE_ED = {"title": "Dune", "authors": [{"key": "/authors/OL1A"}], "works": [{"key": "/works/OL1W"}],
           "number_of_pages": 535, "publish_date": "1987", "covers": [42]}


@pytest.fixture()
def fake_ol(monkeypatch):
    """Заглушка Open Library: відповідає як справжня, а з online=False імітує недоступність."""
    state = {"online": True, "calls": 0}

    def fake_get(url, **kw):
        state["calls"] += 1
        if not state["online"]:
            raise httpx.ConnectTimeout("down")
        req = httpx.Request("GET", url)
        if "/isbn/9780441172719" in url:
            return httpx.Response(200, json=FAKE_ED, request=req)
        if "/isbn/9780547928227" in url:     # видання без авторів: їх треба брати з твору
            return httpx.Response(200, json={"title": "The Hobbit", "works": [{"key": "/works/OL2W"}]}, request=req)
        if "/works/OL2W.json" in url:
            return httpx.Response(200, json={"authors": [{"author": {"key": "/authors/OL2A"}}]}, request=req)
        if "/authors/OL2A" in url:
            return httpx.Response(200, json={"name": "J.R.R. Tolkien"}, request=req)
        if "/authors/OL1A" in url:
            return httpx.Response(200, json={"name": "Frank Herbert"}, request=req)
        if "/search.json" in url:
            return httpx.Response(200, request=req, json={"numFound": 2, "docs": [
                {"key": "/works/OL1W", "title": "Dune", "author_name": ["Frank Herbert"], "cover_i": 1},
                {"key": "/works/OL2W", "title": "Dune Messiah", "author_name": ["Frank Herbert"]}]})
        return httpx.Response(404, request=req)

    monkeypatch.setattr(openlibrary.httpx, "get", fake_get)
    return state


def test_service_endpoints_are_public(client):
    assert client.get("/health").json()["status"] == "ok"
    v = client.get("/version").json()
    assert v["version"] and v["git_commit"]
    m = client.get("/endpoints").json()
    assert m["main"] >= 10
    assert {"method": "GET", "path": "/version"} in [{k: e[k] for k in ("method", "path")} for e in m["endpoints"]]


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "bks_wrong"}])
def test_requests_without_valid_key_get_401(client, headers):
    for method, path in [("GET", "/v1/books"), ("POST", "/v1/books"), ("GET", "/v1/me"), ("GET", "/v1/stats/summary")]:
        assert client.request(method, path, headers=headers).status_code == 401


def test_books_crud_and_progress(client, keys):
    alice, _ = keys
    r = client.post("/v1/books", json={"title": "Кобзар", "authors": "Тарас Шевченко", "pages": 400}, headers=alice)
    assert r.status_code == 201
    book = r.json()
    assert book["status"] == "want" and book["progress_percent"] == 0
    r = client.put(f"/v1/books/{book['id']}/progress", json={"current_page": 100}, headers=alice)
    assert r.json()["status"] == "reading" and r.json()["progress_percent"] == 25 and r.json()["started_on"]
    r = client.patch(f"/v1/books/{book['id']}", json={"status": "finished", "rating": 5}, headers=alice)
    assert r.json()["finished_on"] and r.json()["current_page"] == 400
    assert client.get("/v1/books?status=finished", headers=alice).json()["total"] == 1
    r = client.patch(f"/v1/books/{book['id']}", json={"started_on": "2026-03-01", "finished_on": "2026-03-20"}, headers=alice)
    assert r.json()["finished_on"] == "2026-03-20"
    bad = {"started_on": "2026-03-21", "finished_on": "2026-03-20"}
    assert client.patch(f"/v1/books/{book['id']}", json=bad, headers=alice).status_code == 422
    assert client.post("/v1/books", json={"title": ""}, headers=alice).status_code == 422
    assert client.patch(f"/v1/books/{book['id']}", json={"rating": 9}, headers=alice).status_code == 422
    assert client.delete(f"/v1/books/{book['id']}", headers=alice).status_code == 204
    assert client.get(f"/v1/books/{book['id']}", headers=alice).status_code == 404


def test_keys_see_only_their_books(client, keys):
    alice, bob = keys
    book = client.post("/v1/books", json={"title": "Тигролови"}, headers=alice).json()
    assert client.get(f"/v1/books/{book['id']}", headers=bob).status_code == 404
    assert client.get("/v1/books", headers=bob).json()["total"] == 0
    assert client.delete(f"/v1/books/{book['id']}", headers=bob).status_code == 404


def test_notes(client, keys):
    alice, bob = keys
    book = client.post("/v1/books", json={"title": "Лісова пісня"}, headers=alice).json()
    note = client.post(f"/v1/books/{book['id']}/notes", json={"kind": "quote", "text": "Я в серці маю те, що не вмирає"},
                       headers=alice).json()
    assert len(client.get(f"/v1/books/{book['id']}/notes", headers=alice).json()) == 1
    assert client.delete(f"/v1/notes/{note['id']}", headers=bob).status_code == 404
    assert client.delete(f"/v1/notes/{note['id']}", headers=alice).status_code == 204


def test_import_from_openlibrary_and_cache(client, keys, fake_ol):
    alice, _ = keys
    r = client.post("/v1/books/import", json={"isbn": "978-0-441-17271-9", "status": "reading"}, headers=alice)
    assert r.status_code == 201
    assert r.json()["authors"] == "Frank Herbert" and r.json()["pages"] == 535
    assert client.post("/v1/books/import", json={"isbn": "9780441172719"}, headers=alice).status_code == 409
    calls = fake_ol["calls"]
    assert client.get("/v1/isbn/9780441172719", headers=alice).json()["source"] == "cache"
    assert fake_ol["calls"] == calls
    hobbit = client.post("/v1/books/import", json={"isbn": "9780547928227"}, headers=alice).json()
    assert hobbit["authors"] == "J.R.R. Tolkien"
    similar = client.get(f"/v1/books/{r.json()['id']}/similar", headers=alice).json()
    assert [b["title"] for b in similar["items"]] == ["Dune Messiah"]


def test_openlibrary_down(client, keys, fake_ol):
    alice, _ = keys
    assert client.get("/v1/search?q=dune", headers=alice).status_code == 200
    fake_ol["online"] = False
    from bookshelf import db
    conn = db.connect()
    conn.execute("UPDATE ol_cache SET fetched_at = 0")   # кеш застарів
    conn.commit()
    conn.close()
    r = client.get("/v1/search?q=dune", headers=alice)
    assert r.status_code == 200 and r.json()["source"] == "stale-cache"
    assert client.get("/v1/search?q=nothing-cached", headers=alice).status_code == 503
    assert client.get("/v1/books", headers=alice).status_code == 200   # полиця працює й без Open Library


def test_rate_limit(client, keys):
    _, bob = keys          # у bob ліміт 3 запити за хвилину
    codes = [client.get("/v1/me", headers=bob).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = client.get("/v1/me", headers=bob)
    assert r.headers["Retry-After"] and r.headers["X-RateLimit-Remaining"] == "0"


def test_logs_and_stats(client, keys):
    alice, _ = keys
    client.post("/v1/books", json={"title": "A", "authors": "X", "pages": 100, "status": "finished", "rating": 4},
                headers=alice)
    client.post("/v1/books", json={"title": "B", "authors": "X", "pages": 50}, headers=alice)
    s = client.get("/v1/stats/summary", headers=alice).json()
    assert s["total_books"] == 2 and s["by_status"]["finished"] == 1 and s["top_authors"][0] == {"author": "X", "books": 2}
    y = client.get("/v1/stats/yearly?goal=10", headers=alice).json()
    assert y["finished"] == 1 and y["goal"]["percent"] == 10
    logs = client.get("/v1/logs", headers=alice).json()
    assert logs[0]["path"] == "/v1/stats/yearly" and logs[0]["status"] == 200


def test_cors_preflight(client):
    r = client.options("/v1/books", headers={"Origin": "https://example.test", "Access-Control-Request-Method": "GET",
                                             "Access-Control-Request-Headers": "x-api-key"})
    assert r.headers["access-control-allow-origin"] == "https://example.test"
    r = client.options("/v1/books", headers={"Origin": "https://evil.test", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers
