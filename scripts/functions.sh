source "$DOTFILES_DIR/scripts/utils.sh"

############################ manual install items ########################################

# install a Nerd Font for Termux so powerline/starship glyphs render
function install_termux_font() {
  INFO "Installing Nerd Font for Termux..."
  local font_dir="$HOME/.local/share/fonts/Hack"
  local font="$font_dir/HackNerdFont-Regular.ttf"

  mkdir -p "$HOME/.termux" "$font_dir"
  if ! command -v unzip >/dev/null 2>&1; then
    pkg_install unzip
  fi

  if [ ! -f "$font" ]; then
    download_stdout https://github.com/ryanoasis/nerd-fonts/releases/latest/download/Hack.zip > "$HOME/Hack.zip"
    unzip -q -o "$HOME/Hack.zip" -d "$font_dir"
    rm -f "$HOME/Hack.zip"
  fi

  ln -sf "$font" "$HOME/.termux/font.ttf"
}

# setup fzf
function install_fzf() {
  mkdir -p "$HOME/.local/bin"
  rm -rf "$HOME/.fzf"
  git clone --depth 1 https://github.com/junegunn/fzf.git "$HOME/.fzf"
  cd "$HOME/.fzf" || return
  ./install --bin
  cp bin/* "$HOME/.local/bin/" | return
  cd - || return
}

# install lazygit
function install_lazygit() {
  LAZYGIT_VERSION=$(curl -s "https://api.github.com/repos/jesseduffield/lazygit/releases/latest" | \grep -Po '"tag_name": "v\K[^"]*')
  cd /tmp || return
  curl -Lo lazygit.tar.gz "https://github.com/jesseduffield/lazygit/releases/latest/download/lazygit_${LAZYGIT_VERSION}_Linux_x86_64.tar.gz"
  tar xf lazygit.tar.gz lazygit
  install lazygit "$HOME/.local/bin"
  cd - || return
}

# setup starship
function install_yazi() {
  INFO "Installing yazi"
  sudo install -d -m 0755 /etc/apt/keyrings
  curl -fsSL https://yazi-rs.github.io/builds/yazi-keyring.gpg | sudo tee /etc/apt/keyrings/yazi-keyring.gpg >/dev/null
  echo "deb [signed-by=/etc/apt/keyrings/yazi-keyring.gpg] https://yazi-rs.github.io/builds/ stable main" | sudo tee /etc/apt/sources.list.d/yazi.list >/dev/null
  apt_update
  apt_install yazi file
}

function install_starship() {
  INFO "Installing starship..."
  if [[ "$(uname -o)" == "Android" ]]; then
    # The upstream musl binary is ET_EXEC and cannot run under Termux's
    # libtermux-exec; use the native Android package instead.
    pkg_install starship
    rm -f "$HOME/.local/bin/starship"
    return 0
  fi
  curl -sS https://starship.rs/install.sh -o starship.sh
  chmod +x starship.sh
  ./starship.sh -y --bin-dir "$HOME/.local/bin"
  rm -f starship.sh
}

# install the various zsh components
function zsh_extras() {
  INFO "Setting up zsh extras..."
  # install zgenom
  [ ! -d "$HOME/.zgenom" ] && git clone https://github.com/jandamm/zgenom.git "${HOME}/.zgenom"

  # install zoxide
  # The upstream installer hardcodes /tmp, which Android does not let apps write to.
  local zoxide_script zoxide_installer="$HOME/.zoxide-install.sh"
  zoxide_script="$(download_stdout https://raw.githubusercontent.com/ajeetdsouza/zoxide/main/install.sh)"
  zoxide_script="${zoxide_script//\/tmp\/zoxide_/${TMPDIR:-$HOME}\/zoxide_}"
  printf '%s\n' "$zoxide_script" > "$zoxide_installer"
  bash "$zoxide_installer"
  rm -f "$zoxide_installer"
}

function ensure_spdx_licenses() {
  # pacstall validates pacscript licenses against files in this directory.
  # Some newer Ubuntu images no longer ship the spdx-licenses package, so
  # provide the SPDX identifiers used by our pacscripts when it is missing.
  sudo mkdir -p /usr/share/spdx-licenses
  if ! find /usr/share/spdx-licenses -maxdepth 2 \( -name 'MIT.txt' -o -name 'MIT.xml' \) -print -quit | grep -q .; then
    echo MIT | sudo tee /usr/share/spdx-licenses/MIT.txt >/dev/null
  fi
}

function install_pacstall() {
  INFO "Install pacstall"
  echo Y | sudo bash -c "$(curl -fsSL https://pacstall.dev/q/install)"
  ensure_spdx_licenses
}

function install_chaotic() {
  INFO "Install pacstall"
  echo N | sudo bash -c "$(curl -fsSL https://pacstall.dev/q/ppr)"
  apt_update
  apt_install \
    pacstall
  ensure_spdx_licenses
}

function install_brew() {
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

  eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"
}

# install rust and cargo
function install_rust() {
  INFO "Installing rust"
  curl https://sh.rustup.rs -sSf -o rust.sh
  chmod +x rust.sh
  ./rust.sh -y
  rm -rf rust.sh

  source $HOME/.cargo/env
  rustup install nightly
  rustup default nightly
}

function install_nodejs() {
  INFO "Installing NodeJS"
  # install nvm
  download_stdout https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash

  \. "$HOME/.nvm/nvm.sh"

  # Download and install Node.js:
  nvm install --lts
}

function install_nvim() {
  INFO "Installing NEOVIM..."
  apt_install libfuse2 fuse3
  wget https://github.com/neovim/neovim-releases/releases/download/v0.10.1/nvim.appimage
  sudo mv nvim.appimage /usr/bin/nvim
  sudo chmod u+x /usr/bin/nvim
}

function install_docker() {
  if [ "$system" == "arch" ]; then
    pkg_install="pac_install"
    DOCKER_PACKAGES=("containerd" "docker" "docker-compose")
  else
    pkg_install="apt_install"
    sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null

    apt_update
    DOCKER_PACKAGES=("docker-ce" "docker-ce-cli" "docker-buildx-plugin" "docker-compose-plugin")
  fi

  $pkg_install "${DOCKER_PACKAGES[@]}"

  sudo usermod -a -G docker "$USER"
  if [ ! "$CI" ]; then
    sudo systemctl daemon-reload
    sudo systemctl enable docker
    sudo systemctl start docker
  fi
}

function install_fonts() {
  mkdir -p "$HOME/.local/bin"
  curl -fsSL https://raw.githubusercontent.com/getnf/getnf/main/install.sh | bash
  "$HOME/.local/bin/getnf" -i DejaVuSansMono,DroidSansMono,Hack,Recursive,RobotoMono | true # don't fail on fonts
}

function increase_network_kernel_mem() {
  echo "net.core.rmem_max=26214400" | sudo tee /etc/sysctl.d/10-udp-buffer-sizes.conf
  echo "net.core.rmem_default=26214400" | sudo tee -a /etc/sysctl.d/10-udp-buffer-sizes.conf
}

function install_rvm() {
  curl -fsSL https://raw.githubusercontent.com/rvm/rvm/master/binscripts/rvm-installer | bash -s -- --auto-dotfiles
}

function install_vivaldi() {
  deb_install vivaldi https://downloads.vivaldi.com/stable/vivaldi-stable_7.5.3735.54-1_amd64.deb
}

function devcontainer_extras() {
  # change to zsh as default shell
  sudo chsh -s /usr/bin/zsh

  # ensure that .config is owned by the current user
  if [[ -d $HOME/.config && ! $(stat -c "%U" "$HOME/.config") == "$(whoami)" ]]; then
    sudo chown "$(id -u)":"$(id -g)" "$HOME/.config"
  fi

  sudo ln -sf /usr/bin/clang-19 /usr/bin/clang || true
  sudo ln -sf /usr/bin/clang++-19 /usr/bin/clang++ || true

  # hack to get the proper shell to open when using devcontainer connect and nvim
  echo "export SHELL=zsh" >>"$HOME/.profile"
}

function install_yay() {
  INFO "Setting up an arch based system"
  if [ "$(which yay)" == "" ]; then
    INFO "Setting up yay..."
    [ ! -d /tmp/yay ] && git clone https://aur.archlinux.org/yay.git /tmp/yay
    cd /tmp/yay || exit 1
    makepkg -si --noconfirm
    cd - || exit 1
  else
    INFO "yay already installed"
  fi
}

function nas_extras() {
  WARNING "Remember to create ntfy config at /root/.config/ntfy/ntfy.yml"
  WARNING "Remember to create Pushbullet token at /etc/pushbullet.token (mode 600, root-owned)"

  sudo systemctl enable --now sshd
  sudo systemctl enable --now cockpit.socket

  # SMART monitoring
  sudo install -Dm0644 "$DOTFILES_DIR/smartd.conf" /etc/smartd.conf
  sudo install -Dm0755 "$DOTFILES_DIR/smartd-pushbullet.sh" /usr/local/sbin/smartd-pushbullet.sh
  sudo systemctl enable --now smartd

  # zfs mainenance
  sudo cp "$DOTFILES_DIR/sanoid.conf" /etc/sanoid/
  sudo systemctl daemon-reload
  sudo systemctl enable --now sanoid.timer sanoid-prune.service
  sudo systemctl enable --now zfs-scrub-weekly@zpcachyos.timer
  sudo systemctl enable --now zfs-scrub-monthly@media.timer

  # allow ufw to manage docker traffic
  sudo iptables -I DOCKER-USER -i enp4s0 -s 192.168.1.0/24 -j ACCEPT
  sudo iptables -I DOCKER-USER -i enp5s0 -s 192.168.1.0/24 -j ACCEPT
}

function install_devcontainer_cli() {
  export OS=linux   # also darwin
  export ARCH=amd64 # also 386
  cd /tmp
  wget https://raw.githubusercontent.com/stuartleeks/devcontainer-cli/main/scripts/install.sh
  chmod +x install.sh
  sudo -E ./install.sh
  cd -
}

############################## annoyances ######################################
function sudo_rules() {
  INFO "Setting sudo rules..."
  sudo_rule /sbin/shutdown
  sudo_rule /sbin/reboot

  return 0
}

function install_wezterm() {
  curl -fsSL https://apt.fury.io/wez/gpg.key | sudo gpg --dearmor -o /usr/share/keyrings/wezterm-fury.gpg
  sudo chmod 644 /usr/share/keyrings/wezterm-fury.gpg

  echo 'deb [signed-by=/usr/share/keyrings/wezterm-fury.gpg] https://apt.fury.io/wez/ * *' | sudo tee /etc/apt/sources.list.d/wezterm.list

  apt_update
  apt_install wezterm
}

function install_gh() {
	out=$(mktemp) && wget -nv -O$out https://cli.github.com/packages/githubcli-archive-keyring.gpg
	cat $out | sudo tee /etc/apt/keyrings/githubcli-archive-keyring.gpg > /dev/null
	sudo chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg
	echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
	apt_update
	apt_install gh
}

function install_llvm_lint() {
  local version=${LLVM_LINT_VERSION:-23}
  INFO "Installing clang-format and clang-tidy $version from apt.llvm.org"
  local codename
  codename=$(. /etc/os-release && echo "$VERSION_CODENAME")
  sudo install -d -m 0755 /etc/apt/keyrings
  wget -qO- https://apt.llvm.org/llvm-snapshot.gpg.key | sudo tee /etc/apt/keyrings/apt.llvm.org.asc >/dev/null
  echo "deb [signed-by=/etc/apt/keyrings/apt.llvm.org.asc] http://apt.llvm.org/$codename/ llvm-toolchain-$codename-$version main" | sudo tee /etc/apt/sources.list.d/llvm.list >/dev/null
  # Only the lint tools come from apt.llvm.org; clang and llvm stay on the distro version.
  printf '%s\n' "Package: *" "Pin: origin apt.llvm.org" "Pin-Priority: 100" |
    sudo tee /etc/apt/preferences.d/llvm-lint >/dev/null
  apt_update
  apt_install "clang-format-$version" "clang-tidy-$version" || return 1
  # The distro's unversioned packages own /usr/bin/clang-format etc., which blocks update-alternatives.
  sudo apt-get remove -y clang-format clang-tidy >/dev/null 2>&1 || true
  local tool
  for tool in clang-format clang-tidy git-clang-format; do
    sudo update-alternatives --install "/usr/bin/$tool" "$tool" "/usr/bin/$tool-$version" 100
    sudo update-alternatives --set "$tool" "/usr/bin/$tool-$version"
  done
  sudo update-alternatives --install /usr/bin/clang-format-diff clang-format-diff "/usr/bin/clang-format-diff-$version" 100
  sudo update-alternatives --set clang-format-diff "/usr/bin/clang-format-diff-$version"
  sudo update-alternatives --install /usr/bin/clang-tidy-diff.py clang-tidy-diff.py "/usr/bin/clang-tidy-diff-$version.py" 100
  sudo update-alternatives --set clang-tidy-diff.py "/usr/bin/clang-tidy-diff-$version.py"
}

function install_herdr_app() {
  INFO "Installing herdr-app..."
  # also creates ~/.local/share/applications/herdr-app.desktop and the icon
  curl -fsSL https://releases.herdr.dev/app/install.sh | sh
}

function install_herdr() {
  INFO "Installing herdr..."
  curl -fsSL https://herdr.dev/install.sh | sh
}
