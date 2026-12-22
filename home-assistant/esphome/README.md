# ESPHome RF bridges: Duco ventilation and garden room lights 📡

Two small ESP32-S3 boards with a CC1101 radio, so Home Assistant can talk to two things in our house that only listen to their own remote.

- **The DucoBox Silent on the attic (868 MHz).** Its humidity sensor is way too sensitive. It boosts after a shower, which is fine, but in autumn and winter it then keeps running the entire day. Duco's own Connectivity Board doesn't fit our older main board (`DUCO_BMB_BASIC-2v3`). Swapping the main board means an installer visit, new parts and a fresh calibration, and that gets expensive quickly. So instead the ESP joins the Duco RF network as a wireless controller, and Home Assistant decides when the fan boosts.
- **The LED lights in the garden room (433 MHz).** They're on a Hamulight LED power supply with a touch-wheel dimmer remote. The plan is to record the remote's codes and play them back from Home Assistant.

Both builds use the same board and the **exact same eight wires**. Only the radio module and its antenna differ.

> **Status:** step A, listen only. Neither config transmits anything yet. The hardware is on its way, so none of this has run on a real board yet. I'll update this page once it has.

## Hardware

| Part | Duco build | Garden room build |
| --- | --- | --- |
| Board | ESP32-S3 DevKitC-1 N16R8 with an IPEX (U.FL) antenna connector | same |
| Wi-Fi antenna | 2.4 GHz antenna on the IPEX connector | same |
| Radio | Generic green 'CC1101 868MHz' module, 2.0 mm pads | Ebyte E07-M1101D-TH (433 MHz), 2 x 4 header at 2.54 mm |
| RF antenna | 868 MHz spring antenna, soldered to the ANT pad | 433 MHz spring antenna, already soldered on |
| Wires | Female-female jumpers, cut in half and soldered to the module | Female-female jumpers, no soldering |

Make sure you buy the right frequency! A 433 MHz module won't reach a Duco box, and the other way around. (I almost ordered the wrong one 😅)

## Wiring

```
CC1101          ESP32-S3
------          --------
VCC   --------> 3V3     (never 5Vin!)
GND   --------> GND
MOSI  --------> GPIO1
SCK   --------> GPIO2
MISO  --------> GPIO4
GDO2  --------> GPIO5   433 MHz receive (idle on the Duco build)
GDO0  --------> GPIO6   Duco packet interrupt / 433 MHz transmit
CSN   --------> GPIO7
```

The pin order on the modules themselves:

- **Green 868 MHz module**, one row of 8 pads: VCC, GND, MOSI, SCLK, MISO, GDO2, GDO0, CSN. On the short side are three more pads: GND, ANT, GND. The spring antenna goes in ANT, the middle one.
- **Ebyte E07-M1101D-TH**, 2 x 4 header: 1 GND, 2 VCC, 3 GDO0, 4 CSN, 5 SCK, 6 MOSI, 7 MISO, 8 GDO2. Careful: GND and VCC are the other way around compared to the green module.

A few things I learned while planning this:

- Neither module goes into a breadboard. The green one has 2.0 mm pads (not the usual 2.54 mm), and on the Ebyte's 2 x 4 header the pins next to each other would end up in the same breadboard strip.
- The DevKitC board is wide. Two breadboards side by side work better than one.
- Why wire GDO2 at all? ESPHome's `cc1101` docs recommend two data pins for 433 MHz: GDO0 for sending, GDO2 for receiving. The Duco build doesn't need it, but this way both builds are identical.
- The ESP32-S3 module has a PCB antenna and an IPEX connector. A tiny resistor next to the connector decides which one is active. The `Wi-Fi signal` sensor tells you if the external antenna is doing its job: compare the value with and without it.
- The Duco box and the ESP need some distance. The DucoBox-ESPHome project says at least 60 cm.

## Files

| File | What |
| --- | --- |
| [common/esp32s3-cc1101.yaml](common/esp32s3-cc1101.yaml) | Shared base: board, Wi-Fi, web server, SPI bus, Wi-Fi signal and uptime |
| [duco-rf.yaml](duco-rf.yaml) | Duco, step A: tuned to the Duco RF network, logs every packet with its signal strength |
| [tuinkamer-rf.yaml](tuinkamer-rf.yaml) | Garden room, step A: OOK receiver that logs remote codes, with the frequency adjustable from HA |
| [secrets.example.yaml](secrets.example.yaml) | The secret names the configs expect |

In my own Home Assistant the API keys and OTA passwords are in the device files themselves (that's what the ESPHome wizard does too). In this copy they're `!secret` references.

## Getting started

1. Install the **ESPHome Device Builder** add-on and put these files in `/config/esphome/` (keep the `common` folder).
2. Add the secrets from [secrets.example.yaml](secrets.example.yaml).
3. **First flash over USB.** If you open Home Assistant over plain `http://`, the browser won't allow USB access from the Device Builder. In that case choose **Install > Manual download**, take the factory image and flash it with [ESPHome Web](https://web.esphome.io) in Chrome or Edge. After that every update goes over Wi-Fi.
4. Open the log (in the Device Builder, or at `http://<name>.local`) and look for `CC1101 found! Chip ID: ...`. If you see `Failed to verify CC1101.` instead, check MISO, MOSI, SCK and CSN.

### Duco: what to expect

The log shows a line like `[duco_sniff] 23 bytes, RSSI -61 dBm, LQI 12: ...` for every Duco packet with a valid CRC. Without wireless sensors or controls a DucoBox is a pretty quiet box though, so silence doesn't mean the wiring is wrong. The real test is step B: switch to the `duco_rf` component, press INST on the box, then 'Pair' in Home Assistant.

### Garden room: what to expect

Press every button on the remote and turn the wheel slowly. Every code shows up in the log and in the `RF last code` sensor. The raw pulse timings are logged too, also when no decoder recognises them (there's a switch to turn that off, because it's chatty).

- Same code on every press of the same button? A fixed code, and we can simply play it back.
- A different code every time? A rolling code. Then replaying won't work.
- Nothing at all? Change the `RF frequency` number in Home Assistant (433.92 MHz is the usual one) without reflashing.

## Next steps

- Duco step B: the `duco_rf` component, pairing, and a fan entity with the Duco modes (Auto, Manual Low/Medium/High, Away, Permanent Low/Medium/High).
- A Home Assistant automation that boosts on a quick rise in bathroom humidity, instead of a fixed threshold, and drops back to low when the shower's done.
- Garden room: a transmitter on GDO0 and light entities built from the recorded codes.
- A 3D printed case for both.

## Credits

The Duco side stands on the shoulders of [Henkeh/DucoBox-ESPHome](https://github.com/Henkeh/DucoBox-ESPHome) (the `duco_rf` component and the radio settings in `duco-rf.yaml`), its fork by [FransTwisk](https://github.com/FransTwisk/DucoBox-ESPHome), and the original [Ducobox ESPEasy plugin](https://github.com/arnemauer/Ducobox-ESPEasy-Plugin) by arnemauer. Thanks!
