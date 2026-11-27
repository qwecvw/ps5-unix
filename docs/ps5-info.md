# PS5 Info (extracted from network traffic)

## Firmware
- SDK version: `14.23.00.00-00.00.00.0.1`
- Region: `ru`

## Device
- DeviceId: `31eddc3270876a72ca7c57318dc3f281ab4eaf654c48079e769bf96756e16294`
- MAC (LAN): `5c:84:3c:23:ee:bd`
- IP (local): `10.42.0.188`

## URLs discovered
- Connectivity check: `http://ena.net.playstation.net/netstart/icst`
- Update server: `http://fru01.ps5.update.playstation.net/update/ps5/official/tJMRE80IbXnE9YuG0jzTXgKEjIMoabr6/list/ru/updatelist.xml`
- Update params: `DeviceId=...&sdk_version=14.23.00.00-00.00.00.0.1&force=new`
- STUN: UDP port 3478

## Network behavior
- PS5 system HTTP client follows 302 redirects but does NOT execute JavaScript
- Captive portal browser does NOT auto-open on 14.23
- PS5 checks both HTTP (80) and HTTPS (443)
