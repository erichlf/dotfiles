shopt -s expand_aliases

OS=$(uname -o)
KERNEL=$(uname -s)
KERNEL_RELEASE=$(uname -r)
KERNEL_VERSION=$(uname -v)
NODE=$(uname -n)

BWHITE='\033[1;37m'
GREEN='\033[0;32m'
ORANGE='\033[0;33m'
RED='\033[0;31m'
BRED='\033[1;31m'
RESET='\033[0m'

function LOG() {
  echo -e "$* ${RESET}"
}

function INFO() {
  LOG "${GREEN}$*"
}

function WARN() {
  LOG "${ORANGE}$*"
}

function ERROR() {
  LOG "${RED}$*"
}

function catch() {
  echo -e "\n${BWHITE}[${BRED}ERROR${RESET}${BWHITE}]:${RESET} Installation failed, exiting script..."
  exit 1
}

function download_stdout() {
  local dl_link="${1}"
  if type wget &>/dev/null; then
    wget -qO - "${dl_link}"
  elif type curl &>/dev/null; then
    curl -s "${dl_link}"
  fi
}

# print the current system details
# this expects DOTFILES_DIR and SYSTEM to be defined
function print_details() {
  LOG "${BWHITE}" \
    "
SYSTEM:         $SYSTEM
OS:             $OS
KERNEL:         $KERNEL
KERNEL_RELEASE: $KERNEL_RELEASE
KERNEL_VERSION: $KERNEL_VERSION
NODE:           $NODE
USER:           $(whoami)
HOME:           $HOME
DOTFILES_DIR:   $DOTFILES_DIR
" "${RESET}"
}

function update_git_submodules() {
  INFO "Updating dotfile submodules..."
  git submodule update --init --recursive
}

# function to create my links
# This expects the variable $DOTFILES_DIR to exist
function sym_links() {
  INFO "Creating symlinks..."
  mkdir -p "$HOME/.config"
  stow -v --dotfiles --adopt --dir "$DOTFILES_DIR" --target "$HOME" --restow home
  stow -v --adopt --dir "$DOTFILES_DIR" --target "$HOME/.config/" --restow config

  return 0
}

function ask() {
  read -rp "$1 [$2] " answer
  answer="${answer:-$2}"
  case "$answer" in
  y | Y) return 0 ;;
  n | N) return 1 ;;
  *) ask "$1" "$2" ;;
  esac
}

############################### Ubuntu specifics #########################################
function no_ppa_exists() {
  ppa_added=$(grep ^ /etc/apt/sources.list /etc/apt/sources.list.d/* | grep -v "list.save" | grep -v "deb-src" | grep "deb" | grep -c "$1")
  [ "$ppa_added" == 0 ]
}

function add_ppa() {
  sudo add-apt-repository ppa:"$1" -y
  apt_update

  return 0
}

function apt_update() {
  sudo apt-get -o Acquire::Retries=5 update 1>/dev/null
}

function apt_install() {
  local attempt
  for attempt in 1 2 3; do
    if sudo apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 install -y --fix-missing "$@"; then
      return 0
    fi
    echo "apt-get install failed (attempt ${attempt}/3), retrying..." >&2
    sleep $((attempt * 10))
    apt_update
  done

  return 1
}

function pac_update() {
  sudo pacman -Syu --noconfirm

  return 0
}

function pac_install() {
  sudo pacman -S --needed --noconfirm "$@"

  return 0
}

function yay_install() {
  yay -S --needed --noconfirm "$@" --mflags "--nocheck"

  return 0
}

function yay_update() {
  yay -Syu --noconfirm

  return 0
}

function brew_install() {
  brew install "$@"
}

function snap_install() {
  sudo snap install "$@"

  return 0
}

function deb_install() {
  PACKAGE=$1
  HTTP=$2

  INFO "Installing $PACKAGE"
  mkdir -p "/tmp/$PACKAGE"
  cd "/tmp/$PACKAGE" || exit 1
  wget "$HTTP"
  apt_install ./"$PACKAGE"*.deb
  cd - || exit 1
  rm -rf "/tmp/$PACKAGE"
}

function pacstall_install() {
  sudo pacstall -PIQ -Nc "$@"

  return 0
}

function pip3_install() {
  pip3 install "$@"

  return 0
}

function sudo_rule() {
  INFO "$USER ALL = NOPASSWD: $*" | sudo tee -a /etc/sudoers

  return 0
}

function npm_install() {
  npm install -g "$@"
}

function go_install() {
  go install "$@"
}

function pkg_install() {
  pkg install -y "$@"
}

# set_default_shell [system]
# Defaults to $SYSTEM when called from the installer.
# Termux has no sudo/usermod; termux-tools provides chsh instead.
function set_default_shell() {
  local system="${1:-${SYSTEM:-}}"
  local zsh_path

  if [ -z "$system" ]; then
    case "$(uname -r)" in
    *android*) system="phone" ;;
    esac
  fi

  if ! zsh_path=$(command -v zsh); then
    WARN "zsh not found; skipping default shell change"
    return 0
  fi

  if [[ "$system" == "phone" ]]; then
    if command -v chsh >/dev/null 2>&1; then
      chsh -s "$zsh_path"
    else
      WARN "chsh not available; set your Termux shell manually"
    fi
    return 0
  fi

  sudo usermod -s "$zsh_path" "$(whoami)"
}
