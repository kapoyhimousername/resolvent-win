"""Wi-Fi details for the report: signal, band, channel, and link rate, through the Native Wifi API
(wlanapi.dll).

Since Windows 11 24H2, Windows answers the connection query only for apps that may use location.
When "Let desktop apps access your location" is off, Windows returns "access denied" and this module
reports access "denied", so the app can offer a button to the Location settings page. Nothing else in
Resolvent depends on these details. On Linux they come from NetworkManager and `iw` (linnet.py).
"""

from __future__ import annotations

import ctypes
import sys
from dataclasses import asdict, dataclass
from typing import Any

IS_WINDOWS = sys.platform == "win32"
ERROR_ACCESS_DENIED = 5

PHY_NAMES = {4: "802.11a", 5: "802.11b", 6: "802.11g", 7: "802.11n (Wi-Fi 4)", 8: "802.11ac (Wi-Fi 5)",
             10: "802.11ax (Wi-Fi 6/6E)", 11: "802.11be (Wi-Fi 7)"}


@dataclass
class WifiInfo:
    present: bool = False          # this PC has a Wi-Fi adapter that is connected
    access: str = "ok"             # ok | denied | error
    interface: str = ""
    ssid: str = ""
    bssid: str = ""
    signal_quality: int | None = None   # 0 to 100, as Windows shows it
    rssi_dbm: int | None = None
    channel: int | None = None
    band: str = ""                 # "2.4 GHz", "5 GHz", "6 GHz"
    phy: str = ""
    rx_mbps: float | None = None
    tx_mbps: float | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def band_from_mhz(mhz: float | None) -> str:
    if not mhz:
        return ""
    if 2400 <= mhz < 2500:
        return "2.4 GHz"
    if 4900 <= mhz < 5900:
        return "5 GHz"
    if 5925 <= mhz < 7125:
        return "6 GHz"
    return ""


if IS_WINDOWS:
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8)]

    class WLAN_INTERFACE_INFO(ctypes.Structure):
        _fields_ = [("InterfaceGuid", GUID), ("strInterfaceDescription", ctypes.c_wchar * 256),
                    ("isState", ctypes.c_int)]

    class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
        _fields_ = [("dwNumberOfItems", wintypes.DWORD), ("dwIndex", wintypes.DWORD),
                    ("InterfaceInfo", WLAN_INTERFACE_INFO * 1)]

    class DOT11_SSID(ctypes.Structure):
        _fields_ = [("uSSIDLength", wintypes.ULONG), ("ucSSID", ctypes.c_ubyte * 32)]

    class WLAN_ASSOCIATION_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("dot11Ssid", DOT11_SSID), ("dot11BssType", ctypes.c_int), ("dot11Bssid", ctypes.c_ubyte * 6),
                    ("dot11PhyType", ctypes.c_int), ("uDot11PhyIndex", wintypes.ULONG),
                    ("wlanSignalQuality", wintypes.ULONG), ("ulRxRate", wintypes.ULONG), ("ulTxRate", wintypes.ULONG)]

    class WLAN_SECURITY_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("bSecurityEnabled", wintypes.BOOL), ("bOneXEnabled", wintypes.BOOL),
                    ("dot11AuthAlgorithm", ctypes.c_int), ("dot11CipherAlgorithm", ctypes.c_int)]

    class WLAN_CONNECTION_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("isState", ctypes.c_int), ("wlanConnectionMode", ctypes.c_int),
                    ("strProfileName", ctypes.c_wchar * 256),
                    ("wlanAssociationAttributes", WLAN_ASSOCIATION_ATTRIBUTES),
                    ("wlanSecurityAttributes", WLAN_SECURITY_ATTRIBUTES)]

    class WLAN_RATE_SET(ctypes.Structure):
        _fields_ = [("uRateSetLength", wintypes.ULONG), ("usRateSet", wintypes.USHORT * 126)]

    class WLAN_BSS_ENTRY(ctypes.Structure):
        _fields_ = [("dot11Ssid", DOT11_SSID), ("uPhyId", wintypes.ULONG), ("dot11Bssid", ctypes.c_ubyte * 6),
                    ("dot11BssType", ctypes.c_int), ("dot11BssPhyType", ctypes.c_int), ("lRssi", wintypes.LONG),
                    ("uLinkQuality", wintypes.ULONG), ("bInRegDomain", ctypes.c_ubyte),
                    ("usBeaconPeriod", wintypes.USHORT), ("ullTimestamp", ctypes.c_uint64),
                    ("ullHostTimestamp", ctypes.c_uint64), ("usCapabilityInformation", wintypes.USHORT),
                    ("ulChCenterFrequency", wintypes.ULONG), ("wlanRateSet", WLAN_RATE_SET),
                    ("ulIeOffset", wintypes.ULONG), ("ulIeSize", wintypes.ULONG)]

    class WLAN_BSS_LIST(ctypes.Structure):
        _fields_ = [("dwTotalSize", wintypes.DWORD), ("dwNumberOfItems", wintypes.DWORD),
                    ("wlanBssEntries", WLAN_BSS_ENTRY * 1)]

    wlan_intf_opcode_current_connection = 7
    wlan_intf_opcode_channel_number = 8
    wlan_interface_state_connected = 1


def _query(wl: Any, h: Any, guid: Any, opcode: int) -> tuple[int, Any]:
    size = wintypes.DWORD()
    data = ctypes.c_void_p()
    rc = wl.WlanQueryInterface(h, ctypes.byref(guid), opcode, None, ctypes.byref(size), ctypes.byref(data), None)
    return rc, data


def _info_windows() -> WifiInfo:
    try:
        wl = ctypes.WinDLL("wlanapi.dll")
    except OSError:
        return WifiInfo(detail="This PC has no Wi-Fi service.")
    h = wintypes.HANDLE()
    ver = wintypes.DWORD()
    if wl.WlanOpenHandle(2, None, ctypes.byref(ver), ctypes.byref(h)) != 0:
        return WifiInfo(detail="The WLAN AutoConfig service is not running.")
    try:
        plist = ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)()
        if wl.WlanEnumInterfaces(h, None, ctypes.byref(plist)) != 0:
            return WifiInfo(access="error", detail="Could not list Wi-Fi adapters.")
        try:
            n = plist.contents.dwNumberOfItems
            arr = ctypes.cast(ctypes.byref(plist.contents.InterfaceInfo), ctypes.POINTER(WLAN_INTERFACE_INFO))
            iface = next((arr[i] for i in range(n) if arr[i].isState == wlan_interface_state_connected), None)
            if iface is None:
                return WifiInfo(detail="Wi-Fi is not connected.")
            guid = GUID.from_buffer_copy(iface.InterfaceGuid)
            info = WifiInfo(present=True, interface=iface.strInterfaceDescription)
        finally:
            wl.WlanFreeMemory(plist)
        rc, data = _query(wl, h, guid, wlan_intf_opcode_channel_number)
        if rc == 0 and data:
            info.channel = ctypes.cast(data, ctypes.POINTER(wintypes.ULONG)).contents.value
            wl.WlanFreeMemory(data)
        rc, data = _query(wl, h, guid, wlan_intf_opcode_current_connection)
        if rc == ERROR_ACCESS_DENIED:
            info.access = "denied"
            info.detail = "Windows shares Wi-Fi details only with apps that may use location."
            return info
        if rc != 0 or not data:
            info.access = "error"
            info.detail = f"Windows did not return the connection details (code {rc})."
            return info
        ca = ctypes.cast(data, ctypes.POINTER(WLAN_CONNECTION_ATTRIBUTES)).contents
        aa = ca.wlanAssociationAttributes
        ssid_raw = bytes(aa.dot11Ssid.ucSSID[: aa.dot11Ssid.uSSIDLength])
        info.ssid = ssid_raw.decode("utf-8", errors="replace")
        bssid = bytes(aa.dot11Bssid)
        info.bssid = ":".join(f"{b:02x}" for b in bssid)
        info.signal_quality = int(aa.wlanSignalQuality)
        info.phy = PHY_NAMES.get(int(aa.dot11PhyType), "")
        info.rx_mbps = aa.ulRxRate / 1000.0
        info.tx_mbps = aa.ulTxRate / 1000.0
        dot11ssid = DOT11_SSID.from_buffer_copy(aa.dot11Ssid)
        wl.WlanFreeMemory(data)
        blist = ctypes.POINTER(WLAN_BSS_LIST)()
        if wl.WlanGetNetworkBssList(h, ctypes.byref(guid), ctypes.byref(dot11ssid), 3, False, None,
                                    ctypes.byref(blist)) == 0:
            try:
                n = blist.contents.dwNumberOfItems
                ents = ctypes.cast(ctypes.byref(blist.contents.wlanBssEntries), ctypes.POINTER(WLAN_BSS_ENTRY))
                for i in range(n):
                    e = ents[i]
                    if bytes(e.dot11Bssid) == bssid:
                        info.rssi_dbm = int(e.lRssi)
                        info.band = band_from_mhz(e.ulChCenterFrequency / 1000.0)
                        break
            finally:
                wl.WlanFreeMemory(blist)
        if not info.band and info.channel:
            info.band = "2.4 GHz" if info.channel <= 14 else ""
        return info
    finally:
        wl.WlanCloseHandle(h, None)


def info() -> WifiInfo:
    if not IS_WINDOWS:
        from . import linnet

        try:
            return WifiInfo(**linnet.wifi_info())
        except Exception as e:  # noqa: BLE001  (telemetry must never break a run)
            return WifiInfo(access="error", detail=f"{type(e).__name__}: {e}"[:160])
    try:
        return _info_windows()
    except Exception as e:  # noqa: BLE001  (telemetry must never break a run)
        return WifiInfo(access="error", detail=f"{type(e).__name__}: {e}"[:160])
