---
icon: fontawesome/brands/linux
title: Install on Linux
tags:
  - Installation
  - Linux
---

### Install from repository
The recommended installation method on Linux is to set up the ChilliBits repository on your system and install Spice via
that.

=== ":fontawesome-brands-debian: Debian / Ubuntu"
    To install Spice on Debian or Ubuntu, execute the following commands in your terminal:
    ```sh
    sudo apt-get update
    sudo apt-get install -y ca-certificates curl
    sudo install -d -m 0755 /etc/apt/keyrings
    sudo curl -fsSL https://server.chillibits.com/files/repo/gpg -o /etc/apt/keyrings/chillibits.asc
    . /etc/os-release
    echo "deb [signed-by=/etc/apt/keyrings/chillibits.asc] https://repo.chillibits.com/${ID}-${VERSION_CODENAME} ${VERSION_CODENAME} main" | sudo tee /etc/apt/sources.list.d/chillibits.list
    sudo apt-get update
    sudo apt-get install -y spice
    ```
=== ":fontawesome-brands-fedora: Fedora"
    To install Spice on Fedora, execute the following commands in your terminal:
    ```sh
    sudo dnf -y install dnf-plugins-core
	sudo dnf config-manager --add-repo https://server.chillibits.com/files/repo/fedora.repo
	sudo dnf install spice
    ```
=== ":fontawesome-brands-centos: CentOS"
    To install Spice on CentOS, execute the following commands in your terminal:
    ```sh
    sudo yum install -y yum-utils
	sudo yum-config-manager --add-repo https://server.chillibits.com/files/repo/centos.repo
	sudo yum install spice
    ```

### Install from package file
You can also install Spice from a Linux package.

=== ":fontawesome-brands-debian: Debian / Ubuntu"
    [Download X86_64](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.deb){ .md-button .md-button--primary .md-button--small }
    [Download ARM64](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.deb){ .md-button .md-button--primary .md-button--small }

    To install it, execute the following command:
    ```sh
    dpkg -i <deb-file-name>
    ```
=== ":fontawesome-brands-fedora: Fedora"
    [Download X86_64](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.rpm){ .md-button .md-button--primary .md-button--small }
    [Download ARM64](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.rpm){ .md-button .md-button--primary .md-button--small }

    To install it, execute the following command:
    ```sh
    rpm -U <rpm-file-name>
    ```
=== ":fontawesome-brands-centos: CentOS"
    [Download X86_64](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.rpm){ .md-button .md-button--primary .md-button--small }
    [Download ARM64](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.rpm){ .md-button .md-button--primary .md-button--small }

    To install it, execute the following command:
    ```sh
    rpm -U <rpm-file-name>
    ```

### Install from archive file
If neither of the two installation approaches matched your desire, you also can download an archive file, that contains
all resources that Spice needs to run.

[Download X86_64](https://github.com/spicelang/spice/releases/latest/download/spice_linux_amd64.tar.gz){ .md-button .md-button--primary .md-button--small }
[Download ARM64](https://github.com/spicelang/spice/releases/latest/download/spice_linux_arm64.tar.gz){ .md-button .md-button--primary .md-button--small }

### Use
```sh
spice [options] <input>
```

Spice ships with its package manager [Spice Shaker](https://github.com/spicelang/spice-shaker):
```sh
spice-shaker install <package>
```
