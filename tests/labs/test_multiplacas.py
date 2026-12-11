from collections import Counter

from companies.labs.sectors.validation.hardware.multiple import devices
from companies.platform.sectors.interface.usb_status import inventory, line


def test_secondary_addresses_are_unique_and_management_is_excluded():
    rows = devices()
    counts = Counter(title.split()[0] for title, _, _ in rows)
    assert counts == dict(Rede=3, Vídeo=4, Som=5, Entrada=2, Disco=2, Entropia=2)
    assert len({key for _, key, _ in rows}) == len(rows)
    assert all(args.get("netdev") != "gestao" for _, _, args in rows)


def test_usb_overcurrent_is_attributed_to_port_with_current_device_only(tmp_path):
    port = tmp_path / "1-2:1.0" / "1-2-port4"
    port.mkdir(parents=True)
    device = tmp_path / "1-2.4"
    device.mkdir()
    (port / "over_current_count").write_text("3")
    (device / "idVendor").write_text("1000")
    (device / "idProduct").write_text("1001")
    (device / "product").write_text("Adaptador de áudio")
    (device / "bMaxPower").write_text("100mA")
    item, = inventory(tmp_path)
    assert item["porta"] == "1-2.4" and item["produto"] == "Adaptador de áudio"
    assert "anterior" in line(item)
    assert "Novo registro" in line(item, 2)
    assert "corrente declarada 100mA" in line(item)
    (port / "over_current_count").unlink()
    (device / "idVendor").unlink()
    item, = inventory(tmp_path)
    assert not item["conectado"] and item["sobrecorrencias"] is None
    assert "indisponível" in line(item)


def test_root_hub_reports_empty_port_without_guessing_culprit(tmp_path):
    port = tmp_path / "2-0:1.0" / "usb2-port3"
    port.mkdir(parents=True)
    (port/"over_current_count").write_text("1")
    item, = inventory(tmp_path)
    assert item["porta"] == "2-3"
    assert "nenhum dispositivo enumerado" in line(item)


def test_customer_table_preserves_zero_and_escapes_device_names():
    from companies.labs.sectors.validation.hardware.advice import usb_table
    row = dict(porta="1-2", conectado=True, produto="<Teste>", corrente_declarada="50mA", sobrecorrencias=0)
    table = usb_table([row])
    assert "&lt;Teste&gt;" in table and "<td>0</td>" in table
