"""Renderiza um fragmento nftables opcional para a bancada Debian."""
import argparse
import ipaddress


def fragment(destinations):
    addresses = sorted({ipaddress.ip_address(value) for value in destinations},
                       key=lambda ip: (ip.version, int(ip)))
    if not addresses or any(ip.is_multicast or ip.is_unspecified or
                            ip.is_loopback or getattr(ip, 'scope_id', None)
                            for ip in addresses):
        raise ValueError('Informe endereços unicast explícitos dos serviços.')
    rules = ['table inet guardian_https {', ' chain output {',
             '  type filter hook output priority -5; policy accept;',
             '  oifname "lo" return', '  ct direction reply return']
    for version, family in [(4, 'ip'), (6, 'ip6')]:
        allowed = ', '.join(str(ip) for ip in addresses if ip.version == version)
        if allowed:
            rules.append(f'  {family} daddr {{ {allowed} }} return')
    rules.extend(['  tcp dport 443 counter reject with tcp reset',
                  '  udp dport 443 counter reject', ' }', '}'])
    return '\n'.join(rules) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destinos', nargs='+')
    print(fragment(parser.parse_args().destinos), end='')
