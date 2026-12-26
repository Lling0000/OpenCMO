"""No real network: exercise the same DNS pinning and streaming path as production."""
import asyncio
import gzip
import socket
import time

import httpx
import pytest
import pytest_asyncio

from opencmo.tools import public_fetch


@pytest_asyncio.fixture
async def network(monkeypatch):
    requests = []
    resolved = []
    state = {"handler": lambda request: httpx.Response(200, text="# Public example text")}

    async def resolve(host, port, **kwargs):
        resolved.append(host)
        ip = host if host in {"127.0.0.1", "169.254.169.254", "::1"} else "93.184.216.34"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    async def handler(request):
        requests.append(request)
        result = state["handler"](request)
        if asyncio.iscoroutine(result):
            result = await result
        if result.is_stream_consumed:
            result = httpx.Response(result.status_code, headers=result.headers, stream=BytesStream(result.content))
        return result

    real_client = httpx.AsyncClient

    def client(**kwargs):
        assert kwargs["follow_redirects"] is False
        assert kwargs["trust_env"] is False
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    monkeypatch.setattr(public_fetch.httpx, "AsyncClient", client)
    return state, requests, resolved


@pytest.mark.asyncio
@pytest.mark.parametrize("url", [
    "http://localhost/a", "http://foo.local/a", "http://127.0.0.1/a",
    "http://169.254.169.254/latest/meta-data", "http://[::1]/a",
    "file:///etc/passwd", "https://user:password@example.com", "http://example.com:8081",
])
async def test_private_and_invalid_urls_never_connect(network, url):
    _, requests, _ = network
    with pytest.raises(ValueError):
        await public_fetch.fetch_public_text(url)
    assert requests == []


@pytest.mark.asyncio
async def test_dns_pinning_preserves_host_and_sni(network):
    _, requests, resolved = network
    response = await public_fetch.fetch_public_text("https://example.com/llms.txt")
    assert response.text == "# Public example text"
    assert response.url == "https://example.com/llms.txt"
    assert resolved == ["example.com"]
    assert requests[0].url.host == "93.184.216.34"
    assert requests[0].headers["host"] == "example.com"
    assert requests[0].extensions["sni_hostname"] == "example.com"


@pytest.mark.asyncio
@pytest.mark.parametrize("blocked_ip", ["127.0.0.1", "224.0.0.1", "ff0e::1"])
async def test_mixed_public_private_dns_rejected(network, monkeypatch, blocked_ip):
    async def resolve(*args, **kwargs):
        return [(2, 1, 6, "", (ip, 443)) for ip in ("93.184.216.34", blocked_ip)]
    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    with pytest.raises(ValueError, match="private_url"):
        await public_fetch.fetch_public_text("https://example.com")
    assert network[1] == []


@pytest.mark.asyncio
async def test_redirect_to_private_never_connects(network):
    state, requests, _ = network
    state["handler"] = lambda request: httpx.Response(302, headers={"location": "http://127.0.0.1/secrets"})
    with pytest.raises(ValueError, match="private_url"):
        await public_fetch.fetch_public_text("https://example.com")
    assert len(requests) == 1


@pytest.mark.asyncio
async def test_public_relative_redirect_and_loop_limit(network):
    state, requests, resolved = network
    state["handler"] = lambda request: (
        httpx.Response(302, headers={"location": "/llms.txt"})
        if request.url.path == "/" else httpx.Response(200, text="# redirected content")
    )
    assert (await public_fetch.fetch_public_text("https://example.com")).text == "# redirected content"
    assert resolved == ["example.com", "example.com"]
    requests.clear()
    state["handler"] = lambda request: httpx.Response(302, headers={"location": "/loop"})
    with pytest.raises(ValueError, match="too_many_redirects"):
        await public_fetch.fetch_public_text("https://example.com")
    assert len(requests) == public_fetch.MAX_REDIRECTS + 1


class BytesStream(httpx.AsyncByteStream):
    def __init__(self, data):
        self.data = data

    async def __aiter__(self):
        yield self.data


class Stream(httpx.AsyncByteStream):
    def __init__(self, *, slow=False):
        self.closed = False
        self.slow = slow

    async def __aiter__(self):
        for _ in range(20):
            if self.slow:
                await asyncio.sleep(.01)
            yield b"x" * 65536

    async def aclose(self):
        self.closed = True


@pytest.mark.asyncio
async def test_stream_size_and_timeout_close_response(network):
    state, _, _ = network
    stream = Stream()
    state["handler"] = lambda request: httpx.Response(200, stream=stream)
    with pytest.raises(ValueError, match="response_too_large"):
        await public_fetch.fetch_public_text("https://example.com")
    assert stream.closed
    stream = Stream(slow=True)
    with pytest.raises(TimeoutError, match="deadline"):
        await public_fetch.fetch_public_text("https://example.com", deadline=time.monotonic() + .025)
    assert stream.closed


@pytest.mark.asyncio
async def test_deadline_includes_dns_and_is_shared(network, monkeypatch):
    async def slow_dns(*args, **kwargs):
        await asyncio.sleep(.1)
    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", slow_dns)
    with pytest.raises(TimeoutError, match="deadline"):
        await public_fetch.fetch_public_text("https://example.com", deadline=time.monotonic() + .01)
    assert network[1] == []
    with pytest.raises(TimeoutError, match="deadline"):
        await public_fetch.fetch_public_text("https://example.com", deadline=time.monotonic() - 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("headers, error", [
    ({"content-length": "1048577"}, "response_too_large"),
    ({"content-encoding": "gzip"}, "unsupported_content_encoding"),
    ({"content-encoding": "br"}, "unsupported_content_encoding"),
    ({"content-encoding": "deflate"}, "unsupported_content_encoding"),
])
async def test_reject_oversized_header_and_compressed_body(network, headers, error):
    state, _, _ = network
    state["handler"] = lambda request: httpx.Response(200, headers=headers, stream=Stream())
    with pytest.raises(ValueError, match=error):
        await public_fetch.fetch_public_text("https://example.com")


@pytest.mark.asyncio
@pytest.mark.parametrize("encoding", ["gzip", "X-GZip"])
@pytest.mark.parametrize("members", [(b"hello",), (b"hello", b"", b" world")])
async def test_audit_decodes_gzip_and_updates_headers(network, encoding, members):
    body = b"".join(gzip.compress(member, mtime=0) for member in members)
    headers = {"content-encoding": encoding, "content-length": str(len(body)), "content-type": "text/html"}
    network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
    response = await public_fetch.fetch_public_text("https://example.com")
    assert response.content == b"".join(members)
    assert "content-encoding" not in response.headers
    assert int(response.headers["content-length"]) == len(response.content)


@pytest.mark.asyncio
async def test_site_audit_reads_concatenated_gzip_html(network):
    from opencmo.tools.site_audit import _crawl_page

    body = gzip.compress(b"<h1>Example</h1>", mtime=0) + gzip.compress(b"<p>Two words</p>", mtime=0)
    headers = {"content-encoding": "gzip", "content-type": "text/html"}
    network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
    page = await _crawl_page("https://example.com")
    assert page["h1s"] == ["Example"]
    assert page["word_count"] == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [0, -1])
async def test_gzip_member_boundary_at_or_just_before_chunk_end(network, offset):
    # Pad the first member with a NUL-terminated gzip comment (FCOMMENT).
    first = gzip.compress(b"first", mtime=0)
    comment = b"a" * (65536 + offset - len(first) - 1) + b"\0"
    body = first[:3] + b"\x10" + first[4:10] + comment + first[10:] + gzip.compress(b"second", mtime=0)
    headers = {"content-encoding": "gzip"}
    network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
    assert (await public_fetch.fetch_public_text("https://example.com")).content == b"firstsecond"


@pytest.mark.asyncio
@pytest.mark.parametrize("allowed", [None, frozenset({"text/plain"})])
async def test_gzip_members_share_limit_and_require_complete_stream(network, allowed):
    headers = {"content-encoding": "x-gzip", "content-type": "text/plain"}
    member = gzip.compress(b"x" * 64, mtime=0)

    async def fetch(body):
        network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
        return await public_fetch.fetch_public_text("https://example.com", max_bytes=128, allowed_content_types=allowed)

    assert (await fetch(member * 2)).content == b"x" * 128
    for body in (member * 3, gzip.compress(b"x" * 65536, mtime=0)):
        with pytest.raises(ValueError, match="response_too_large"):
            await fetch(body)
    for body in (b"", member + b"junk", member + member[:-1], member + member[:-8] + bytes(8)):
        with pytest.raises(ValueError, match="unsupported_content_encoding"):
            await fetch(body)


async def invoke(tool, url):
    import json

    from agents.tool_context import ToolContext
    return await tool.on_invoke_tool(ToolContext(context=None, tool_name=tool.name, tool_call_id="test", tool_arguments=json.dumps({"url": url})), json.dumps({"url": url}))


@pytest.mark.asyncio
async def test_tools_report_errors_and_not_found_without_real_network(network):
    from opencmo.tools.ai_crawler_check import check_llms_txt
    from opencmo.tools.llmstxt import generate_llmstxt, validate_llmstxt
    for tool in (check_llms_txt, validate_llmstxt):
        result = await invoke(tool, "http://localhost")
        assert "Error" in result and "private_url" in result
    assert "Could not generate" in await invoke(generate_llmstxt, "http://localhost")
    assert network[1] == []
    network[0]["handler"] = lambda request: httpx.Response(404)
    assert "Not Found" in await invoke(check_llms_txt, "https://example.com")
    assert "No llms.txt found" in await invoke(validate_llmstxt, "https://example.com")


@pytest.mark.asyncio
async def test_tools_success_and_generation_share_deadline(network, monkeypatch):
    from opencmo.tools import llmstxt
    from opencmo.tools.ai_crawler_check import check_llms_txt
    content = "# Example\n> Description\n## Main\n- [Home](https://example.com)"
    network[0]["handler"] = lambda request: httpx.Response(200, text=content)
    assert "llms.txt Found" in await invoke(check_llms_txt, "https://example.com")
    assert "✅ Valid" in await invoke(llmstxt.validate_llmstxt, "https://example.com")
    deadlines = []
    async def fetch(url, *, deadline):
        deadlines.append(deadline)
        text = '<title>Example</title><a href="/about">About</a>'
        return httpx.Response(200, text=text)
    monkeypatch.setattr(llmstxt, "fetch_public_text", fetch)
    assert "Generated llms.txt" in await invoke(llmstxt.generate_llmstxt, "https://example.com")
    assert len(deadlines) == 3
    assert len(set(deadlines)) == 1


@pytest.mark.asyncio
async def test_missing_location_and_connection_error(network):
    state, _, _ = network
    state["handler"] = lambda request: httpx.Response(302)
    with pytest.raises(ValueError, match="invalid_redirect"):
        await public_fetch.fetch_public_text("https://example.com")

    def fail(request):
        raise httpx.ConnectError("connection failed", request=request)
    state["handler"] = fail
    from opencmo.tools.ai_crawler_check import check_llms_txt
    from opencmo.tools.llmstxt import validate_llmstxt
    for tool in (check_llms_txt, validate_llmstxt):
        assert "connection failed" in await invoke(tool, "https://example.com")


@pytest.mark.asyncio
async def test_caller_cancellation_closes_stream(network):
    stream = Stream(slow=True)
    network[0]["handler"] = lambda request: httpx.Response(200, stream=stream)
    task = asyncio.create_task(public_fetch.fetch_public_text("https://example.com"))
    await asyncio.sleep(.02)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert stream.closed


@pytest.mark.asyncio
async def test_knowledge_redirect_and_binary_limit(network, monkeypatch):
    from opencmo.rag import fetching

    state, requests, _ = network
    monkeypatch.setattr(fetching, "MAX_BYTES", 4)
    state["handler"] = lambda request: (
        httpx.Response(302, headers={"location": "/doc"}) if request.url.path == "/"
        else httpx.Response(200, content=b"%PDF", headers={"content-type": "Application/PDF; name=doc"})
    )
    assert await fetching.fetch_public_url("https://example.com") == (b"%PDF", "application/pdf", "https://example.com/doc")
    assert len(requests) == 2 and requests[1].headers["accept-encoding"] == "identity"
    monkeypatch.setattr(fetching, "MAX_BYTES", 3)
    with pytest.raises(ValueError, match="file_too_large"):
        await fetching.fetch_public_url("https://example.com/doc")
    state["handler"] = lambda request: httpx.Response(200, stream=BytesStream(b"hi"), headers={"content-encoding": "gzip"})
    with pytest.raises(ValueError, match="unsupported_content_encoding"):
        await fetching.fetch_public_url("https://example.com/doc")


@pytest.mark.asyncio
async def test_preserve_public_host_authority_and_reject_bad_lengths(network):
    state, requests, _ = network
    await public_fetch.fetch_public_text("https://example.org:80/path")
    assert requests[0].headers["host"] == "example.org:80"
    state["handler"] = lambda request: httpx.Response(200, stream=BytesStream(b"hi"), headers={"content-length": "-1"})
    with pytest.raises(ValueError, match="invalid_content_length"):
        await public_fetch.fetch_public_text("https://example.org")


@pytest.mark.asyncio
@pytest.mark.parametrize("address", [
    "64:ff9b::a9fe:a9fe", "64:ff9b::7f00:1", "64:ff9b::a00:1", "fec0::1",
    "::ffff:127.0.0.1", "2002:7f00:1::1", "2001:0:808:808::80ff:fffe",
])
async def test_nonpublic_ipv6_literal_and_mixed_answers_never_connect(network, monkeypatch, address):
    with pytest.raises(ValueError, match="private_url_not_allowed"):
        await public_fetch.fetch_public_text(f"https://[{address}]/")
    assert not network[2]

    async def resolve(*args, **kwargs):
        return [(socket.AF_INET6, 1, 6, "", (ip, 443, 0, 0)) for ip in ("2606:4700:4700::1111", address)]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    with pytest.raises(ValueError, match="private_url_not_allowed"):
        await public_fetch.fetch_public_text("https://example.org")
    assert not network[1]


@pytest.mark.asyncio
@pytest.mark.parametrize("url", [
    "https://localhost。/", "https://server。local/", "https://127。0。0。1/", "https://@example.org/",
    "https://example.org:bad/", "https://[not-an-ip]/", "http://127.1/", "http://0x7f000001/",
])
async def test_invalid_or_local_canonical_host_rejected_before_dns(network, url):
    with pytest.raises(ValueError):
        await public_fetch.fetch_public_text(url)
    assert not network[1] and not network[2]


@pytest.mark.asyncio
async def test_pool_revalidates_idna_and_isolates_hostnames_on_shared_address(network):
    _, requests, resolved = network
    async with public_fetch.PublicFetchPool() as pool:
        for url in ["https://bücher。example/", "https://xn--bcher-kva.example/doc", "https://example.org/"]:
            await public_fetch.fetch_public_text(url, pool=pool)
        clients = list(pool._clients.values())
        assert len(clients) == 2
    assert all(client.is_closed for client in clients)
    assert resolved == ["xn--bcher-kva.example", "xn--bcher-kva.example", "example.org"]
    assert [r.extensions["sni_hostname"] for r in requests] == resolved
    assert [r.headers["host"] for r in requests] == resolved


@pytest.mark.asyncio
async def test_public_ipv6_is_pinned(network, monkeypatch):
    address = "2606:4700:4700::1111"

    async def resolve(host, port, **kwargs):
        assert host == address
        return [(socket.AF_INET6, 1, 6, "", (address, port, 0, 0))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    await public_fetch.fetch_public_text(f"https://[{address}]/")
    assert network[1][0].url.host == address
    assert network[1][0].headers["host"] == f"[{address}]"


@pytest.mark.asyncio
@pytest.mark.parametrize("status, mime, expected", [
    (404, "text/plain", httpx.HTTPStatusError), (500, "application/pdf", httpx.HTTPStatusError),
    (200, "video/mp4", ValueError), (200, "application/octet-stream", ValueError),
])
async def test_knowledge_rejects_headers_without_reading_body(network, status, mime, expected):
    from opencmo.rag.fetching import fetch_public_url

    class UnreadStream(Stream):
        async def __aiter__(self):
            raise AssertionError("body read before status and content-type validation")

    stream = UnreadStream()
    network[0]["handler"] = lambda request: httpx.Response(status, headers={"content-type": mime}, stream=stream)
    with pytest.raises(expected):
        await fetch_public_url("https://example.org/doc")
    assert stream.closed


@pytest.mark.asyncio
@pytest.mark.parametrize("encoding", ["", "identity", "gzip"])
async def test_knowledge_binary_encoding_and_timeout(network, encoding):
    from opencmo.rag.fetching import fetch_public_url

    data = b"%PDF" + bytes(range(256)) * 512
    body = gzip.compress(data, mtime=0) if encoding == "gzip" else data
    headers = {"content-type": "application/pdf", "content-encoding": encoding, "content-length": str(len(body))}
    network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
    url = "https://example.org/doc"
    assert await fetch_public_url(url) == (data, "application/pdf", url)
    assert 20 < network[1][0].extensions["timeout"]["read"] <= 30


@pytest.mark.asyncio
@pytest.mark.parametrize("body, error", [
    (gzip.compress(b"x" * 65536, mtime=0), "file_too_large"),
    (gzip.compress(b"abc", mtime=0)[:-1], "unsupported_content_encoding"),
    (b"invalid", "unsupported_content_encoding"),
])
async def test_knowledge_rejects_oversized_or_invalid_gzip(network, monkeypatch, body, error):
    from opencmo.rag import fetching

    monkeypatch.setattr(fetching, "MAX_BYTES", 128)
    headers = {"content-type": "text/plain", "content-encoding": "gzip"}
    network[0]["handler"] = lambda request: httpx.Response(200, headers=headers, stream=BytesStream(body))
    with pytest.raises(ValueError, match=error):
        await fetching.fetch_public_url("https://example.org/doc")
