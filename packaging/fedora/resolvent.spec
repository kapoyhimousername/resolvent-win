# Fedora package. Build it with packaging/fedora/build.sh on Fedora.
# One package serves every Fedora release. Files in site-packages would tie it to the Python of one release (3.14 in
# Fedora 44), and dnf would refuse it on the next. So the program lies in /usr/share/resolvent, and Release has no dist tag.
%{!?resolvent_version: %global resolvent_version 0.0.0}
%{!?dns_version: %global dns_version 0}
%global app_id io.github.kapoyhimousername.Resolvent

Name:           resolvent
Version:        %{resolvent_version}
Release:        1
Summary:        Find the DNS server that works best on this network
License:        GPL-3.0-only AND ISC AND OFL-1.1 AND MIT
URL:            https://github.com/kapoyhimousername/resolvent-win
Source0:        resolvent.tar.gz
BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils
Requires:       python3 >= 3.13
Requires:       python3-pyside6
Requires:       qt6-qtdeclarative
Requires:       python3-aioquic >= 1.3
Requires:       python3-httpx
Requires:       python3-h2
Requires:       python3-certifi
Requires:       python3-tomli-w
Requires:       python3-asyncssh
Requires:       python3-keyring
Requires:       hicolor-icon-theme
Requires:       iproute
Requires:       iputils
Provides:       bundled(python3dist(dnspython)) = %{dns_version}
# Name of the Wi-Fi network, its band and its signal
Recommends:     NetworkManager
Recommends:     iw
# The DNS servers that systemd-resolved uses
Recommends:     systemd-resolved
# The notification at the end of a test
Recommends:     libnotify
# Older versions of Qt keep the Wayland part in a package of its own
Recommends:     qt6-qtwayland

%description
Resolvent asks many DNS servers over six protocols, compares speed, reliability and answers on your own network, and says
which server to use and how to set it.

%prep
%autosetup -n resolvent

%build
# Nothing to build. The program is Python and QML.

%install
install -d %{buildroot}%{_datadir}/resolvent %{buildroot}%{_bindir}
cp -r src/resolvent vendor/dns vendor/dnspython-*.dist-info %{buildroot}%{_datadir}/resolvent/
printf '#!/usr/bin/python3\nimport sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, "%{_datadir}/resolvent")\nfrom resolvent.cli import main\nsys.exit(main())\n' > %{buildroot}%{_bindir}/resolvent
chmod 755 %{buildroot}%{_bindir}/resolvent
# Bytecode for the Python of the build. A Fedora release with another Python ignores it and compiles at the start. The start
# script writes none, because files that root would leave there are unknown to the package and survive its removal.
%py_byte_compile %{python3} %{buildroot}%{_datadir}/resolvent
desktop-file-install --dir %{buildroot}%{_datadir}/applications packaging/linux/%{app_id}.desktop
for s in 16 24 32 48 64 96 256 512; do
  install -Dm644 assets/icons/png/resolvent-$s.png %{buildroot}%{_datadir}/icons/hicolor/${s}x${s}/apps/%{app_id}.png
done

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/%{app_id}.desktop

%files
%license LICENSE
%doc README.md THIRD_PARTY_NOTICES.md
%{_datadir}/resolvent/
%{_bindir}/resolvent
%{_datadir}/applications/%{app_id}.desktop
%{_datadir}/icons/hicolor/*/apps/%{app_id}.png
