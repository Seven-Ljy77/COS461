#!/bin/bash

set -e

MININET_VERSION="stable-2.3.0"
MININET_ARCHIVE="/vagrant/包/mininet-${MININET_VERSION}.tar.gz"

cd /home/vagrant

sudo apt-get update
sudo apt-get install -y python3 unzip net-tools git

if [ ! -x mininet/util/install.sh ]; then
    if [ -f "$MININET_ARCHIVE" ]; then
        tar -xzf "$MININET_ARCHIVE"
    else
        git clone --depth 1 -b "$MININET_VERSION" \
            https://gitlab.cs.washington.edu/561p-course-staff/mininet.git mininet
    fi
fi

setup_project() {
    local shared=$1 target=$2 repo=$3
    if [ -d "$target/topos" ] && [ -d "$target/pox" ]; then
        return
    fi
    if [ -e "$target" ]; then
        printf 'Incomplete project directory %s. Rename it before retrying.\n' "$target" >&2
        return 1
    fi
    if [ -d "$shared/topos" ] && [ -d "$shared/pox" ]; then
        cp -rp "$shared" "$target"
    else
        git clone "$repo" "$target"
    fi
}

setup_project /vagrant/project1 project-1 https://gitlab.cs.washington.edu/561p-course-staff/project-1-starter
setup_project /vagrant/project2 project-2 https://gitlab.cs.washington.edu/561p-course-staff/project-2-starter
