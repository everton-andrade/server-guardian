"""Network parser safety, partial-failure and integration fixtures."""

from pathlib import Path

import pytest

from modules.module_02.network import (
    collect_network,
    parse_addresses,
    parse_proc_sockets,
    parse_routes,
)


def test_addresses() -> None:
    data = [{"ifname": "eth0", "operstate": "UP", "addr_info": [
        {"family": "inet", "local": "192.0.2.5", "prefixlen": 24},
        {"family": "inet6", "local": "2001:db8::1", "prefixlen": 64}]}]
    result = parse_addresses(data)
    assert result[0]["addresses"][1]["family"] == "inet6"


def test_addresses_invalid_family() -> None:
    with pytest.raises(ValueError):
        parse_addresses([{"ifname": "eth0", "addr_info": [
            {"family": "inet", "local": "::1", "prefixlen": 64}]}])


def test_addresses_invalid_prefix() -> None:
    with pytest.raises(ValueError):
        parse_addresses([{"ifname": "eth0", "addr_info": [
            {"family": "inet", "local": "192.0.2.1", "prefixlen": True}]}])


def test_routes() -> None:
    result = parse_routes([{"dst": "default", "gateway": "192.0.2.1", "dev": "eth0"}], 4)
    assert result[0]["gateway"] == "192.0.2.1"


def test_wrong_gateway_family() -> None:
    with pytest.raises(ValueError):
        parse_routes([{"gateway": "::1"}], 4)


def test_tcp_listen_only() -> None:
    text = ("sl local_address rem_address st\n"
            "0: 0100007F:0016 00000000:0000 0A 0 0 0\n"
            "1: 0100007F:0050 00000000:0000 01 0 0 0\n")
    result = parse_proc_sockets(text, "tcp")
    assert result == [{"protocol": "tcp", "address": "127.0.0.1", "port": 22,
                       "state": "listen"}]


def test_udp_bound() -> None:
    text = "sl local_address rem_address st\n0: 00000000:0035 00000000:0000 07 0 0 0\n"
    assert parse_proc_sockets(text, "udp")[0]["port"] == 53


def test_invalid_socket() -> None:
    with pytest.raises(ValueError):
        parse_proc_sockets("garbage\n", "tcp")


def test_missing_sources_are_not_empty_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("modules.module_02.network.shutil.which", lambda _: None)
    result = collect_network(tmp_path)
    assert result["complete"] is False
    assert result["observations"]["interfaces"]["status"] == "unavailable"
    assert result["observations"]["sockets_tcp"]["value"] is None


def test_proc_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("modules.module_02.network.shutil.which", lambda _: None)
    path = tmp_path / "net"
    path.mkdir()
    (path / "tcp").write_text(
        "sl local_address rem_address st\n0: 0100007F:0016 00000000:0000 0A 0 0 0\n")
    result = collect_network(tmp_path)
    assert result["observations"]["sockets_tcp"]["value"][0]["port"] == 22
