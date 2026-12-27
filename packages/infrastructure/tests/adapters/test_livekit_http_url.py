from infrastructure.adapters.livekit.livekit_http_url import livekit_ws_to_http_base


def test_wss_to_https() -> None:
    assert livekit_ws_to_http_base("wss://x.livekit.cloud") == "https://x.livekit.cloud"


def test_ws_to_http() -> None:
    assert livekit_ws_to_http_base("ws://localhost:7880") == "http://localhost:7880"
