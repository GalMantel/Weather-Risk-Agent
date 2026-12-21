import httpx
import respx

from app.data.http import get_json


@respx.mock
async def test_get_json_retries_429_with_retry_after():
    route = respx.get("https://x.test/a").mock(side_effect=[
        httpx.Response(429, headers={"Retry-After": "7"}, json={"error": True}),
        httpx.Response(200, json={"ok": 1}),
    ])
    waits = []

    async def fake_sleep(s):
        waits.append(s)

    async with httpx.AsyncClient() as c:
        assert await get_json(c, "https://x.test/a", sleep=fake_sleep) == {"ok": 1}
    assert route.call_count == 2 and waits == [7.0]


@respx.mock
async def test_get_json_gives_up_after_retries():
    respx.get("https://x.test/a").mock(return_value=httpx.Response(429, headers={"Retry-After": "1"}))

    async def fake_sleep(s):
        pass

    async with httpx.AsyncClient() as c:
        try:
            await get_json(c, "https://x.test/a", sleep=fake_sleep)
            raise AssertionError("expected HTTPStatusError")
        except httpx.HTTPStatusError as e:
            assert e.response.status_code == 429
