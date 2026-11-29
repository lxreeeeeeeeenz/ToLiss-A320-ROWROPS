<p align="center">
  <img src="docs/images/banner.png" alt="ToLiss A320neo ROW/ROP — Runway Overrun Warning & Protection" width="100%">
</p>

<p align="center">
  <b>Runway Overrun Warning &amp; Protection for the ToLiss A320neo, operated the way real crews do.</b><br>
  <sub>X-Plane 12 · ToLiss A320neo V1.2.1 or newer · Windows</sub>
</p>

<h1 align="center">⚠️ Does NOT work on ToLiss A320neo V1.3.2</h1>
<h2 align="center">Only versions before V1.3.2. The V1.3.2 plugin is obfuscated.</h2>

<p align="center">
  <a href="../../releases"><img alt="Download" src="https://img.shields.io/badge/download-latest%20release-f5a623?style=for-the-badge"></a>
  <img alt="Status" src="https://img.shields.io/badge/status-beta-40c8ff?style=for-the-badge">
</p>

---

## Fly it like the line

On the real A320neo, runway overrun protection is something you **set up and brief**. You don't just tick an option. You read the runway condition from the ATIS, you set it on the panel, and the aircraft then watches your energy against the runway you're landing on.

This mod brings that workflow into the ToLiss A320neo:

1. **Set up the approach.** Get the runway condition from ATIS and set the **ROW/ROP** selector to **DRY** or **WET**.
2. **Cross-check.** The selected condition shows on the **ND**, so both pilots can see it at a glance.
3. **Land.** If the aircraft predicts it won't stop on the remaining runway, **ROW/ROP** warns you on screen and with aural callouts.

## The ROW/ROP selector

<p align="center">
  <img src="docs/images/rowrop-knob.png" alt="ROW/ROP selector on the First Officer main panel, next to AUTO/BRK and A/SKID &amp; N/W STRG" width="520">
</p>

The **ROW/ROP** knob is a real 3D cockpit part. It sits on the **First Officer's main panel**, right under **A/SKID &amp; N/W STRG** and next to **AUTO/BRK**. **Click it to switch between WET and DRY.** The knob is textured and lit to match the rest of the ToLiss panel.

## Features

| | |
|---|---|
| **ROW / ROP alerts** | Text warnings, plus aural callouts¹ |
| **Runway condition** | **WET / DRY** selection, shown on the **ND** |
| **Cockpit selector** | 3D **ROW/ROP** knob on the F/O main panel |
| **T.O SURV** | Takeoff surveillance comes on with ROW/ROPS |
| **ISCS integration** | **HAS ROW/ROPS** option on the *Aircraft Configuration* page |
| **Panel layout** | **TERR ON ND** moved down to make room for the selector |
| **FlyWithLua (optional)** | On-screen indicator in `extras/FlyWithLua/` |

<sub>¹ Aural callouts are confirmed with the <i>ToLiss Hijacking</i> sound package. They are <b>not yet tested with the stock ToLiss sounds</b>.</sub>

## Installation

> **Requires:** Windows · X-Plane 12 · **ToLiss A320neo V1.2.1 or newer** (tested on V1.2.1)

1. Download the zip from **[Releases](../../releases)** and extract it.
2. Double-click **`INSTALL.bat`**.
3. Start X-Plane. ROW/ROPS is already **on** (*ISCS → HAS ROW/ROPS = YES*).

If the installer says it couldn't turn it on, open the **ISCS → AIRCRAFT CONFIGURATION** page, set **HAS ROW/ROPS** and save:

| Setting | Behaviour |
|---|---|
| **YES** | Always on |
| **AUTO** | Only on liveries with `has_RwyOverrunProt = YES` |
| **NO** | Off. This also turns off T.O SURV |

### Uninstall

Close X-Plane and run **`UNINSTALL.bat`**. **Keep the `ROWROPS_backup` folder**, because the uninstaller restores your original files from it.

## How it works

No ToLiss files are included in this repository or in the release. The package contains only **small patches** (`files/patches/*.rrp`) that the installer applies to **your own copy** of the aircraft:

- The systems plugin is patched by locating the code it needs inside your copy, not by a fixed version number or file hash. That is why newer ToLiss versions can work too.
- The cockpit object files are checked by **SHA-256** before and after patching. If yours are different, the knob is skipped and the system still works, defaulting to WET.
- Originals are **backed up** before anything is changed.
- The build scripts that generate the patches and the knob model are in `source/`.

## Credits

- **ToLiss**: the A320neo aircraft and systems plugin. All rights to the aircraft belong to ToLiss.
- **ROW/ROP knob shape**: *Airbus A320 Switching Knob - V2* by **Mark Ayton [MANTOGA]** (Printables), licensed **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)**. It was converted to X-Plane OBJ, scaled, retextured and placed on the panel. The knob geometry (`files/patches/knobs.obj.rrp`, `source/knob-model/`) remains under CC BY-NC-SA 4.0: no commercial use, and share adaptations under the same license.

<sub>Airbus and A320 are trademarks of Airbus. This project is not affiliated with Airbus or ToLiss. For flight simulation use only.</sub>

---

<details>
<summary><b>🇧🇷 Português</b></summary>

### ROW/ROP no ToLiss A320neo

No A320neo real, a proteção contra *overrun* faz parte do **briefing**. Você pega a condição da pista no ATIS, seleciona **DRY** ou **WET** no painel e o avião monitora a energia contra a pista em uso. Este mod traz essa operação para o ToLiss A320neo.

- Knob **ROW/ROP** 3D no painel do primeiro oficial (clique alterna **WET/DRY**)
- **WET / DRY** no ND, alertas ROW/ROP em texto e chamadas sonoras (confirmadas com o pacote *ToLiss Hijacking*; **não testado com o som original**)
- **T.O SURV**, opção no ISCS, **TERR ON ND** reposicionado

**Requisitos:** Windows, X-Plane 12, ToLiss A320neo V1.2.1 ou mais novo (testado na V1.2.1)

**Instalar:** baixe em [Releases](../../releases), extraia e dê dois cliques em **`INSTALL.bat`**. O ROW/ROPS já vem **ligado**. Se o instalador avisar que não conseguiu, ligue em **ISCS → AIRCRAFT CONFIGURATION** e salve.

**Desinstalar:** feche o X-Plane e rode **`UNINSTALL.bat`**. Mantenha a pasta `ROWROPS_backup`.

</details>
