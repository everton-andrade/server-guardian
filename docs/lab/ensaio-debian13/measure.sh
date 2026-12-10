set -eu
p=$1
mkdir -p "$HOME/results/$p"
cd "$HOME/results/$p"
cat /proc/sys/kernel/random/boot_id > boot
uname -r > kernel
sudo sysctl fs.protected_fifos fs.protected_hardlinks fs.suid_dumpable kernel.kptr_restrict kernel.dmesg_restrict > sysctl
ss -lntu > listeners
out=$PWD
cd /opt/guardian-bench/lynis
sudo /opt/guardian-bench/lynis/lynis audit system --quick --no-colors --log-file "$out/lynis.log" --report-file "$out/lynis.dat" > "$out/lynis.stdout"
