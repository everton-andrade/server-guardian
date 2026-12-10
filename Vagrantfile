# Server Guardian v0.2.0 — disposable clean Ubuntu 22.04 + libvirt lab.
Vagrant.configure("2") do |config|
  config.vm.box = "generic/ubuntu2204"
  config.vm.box_version = "4.3.12"
  config.vm.hostname = "guardian-clean-2204"

  config.vm.provider "libvirt" do |libvirt|
    libvirt.memory = 1024
    libvirt.cpus = 2
  end

  # The generic libvirt box does not reliably mount /vagrant. Rsync is explicit.
  config.vm.synced_folder ".", "/vagrant", type: "rsync",
    rsync__exclude: [".git/", ".vagrant/", "__pycache__/", "*.pyc", ".controller-venv/", "**/.venv/", "**/.pytest_cache/", "*.sqlite3", "sg-module00-controller-agent-v0.1/bootstrap/known_hosts", "sg-module00-controller-agent-v0.1/bootstrap/ssh_config", "sg-module00-controller-agent-v0.1/bootstrap/agent-public.json"]

  # No forwarded application ports in the clean baseline.
  config.vm.provision "shell", name: "network", path: "provisioning/01-network.sh"
  config.vm.provision "shell", name: "dependencies", path: "provisioning/02-dependencies.sh"
  config.vm.provision "shell", name: "validation", path: "provisioning/03-validation.sh"
  config.vm.provision "shell", name: "agent", path: "provisioning/04-agent.sh"
end

# Controller enrollment happens on the HOST through ./lab.sh, not in provisioning.
# This step installs only the Agent package, not identities or trust material.
