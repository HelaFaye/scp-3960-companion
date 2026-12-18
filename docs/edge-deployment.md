# Edge deployment: VexRock / Orange Pi 5 Plus

**Status: implementation and test scaffolding only. No physical board, Waydroid client, or MI50 qualification is claimed.** See [vexrock-deployment.md](vexrock-deployment.md) for the operator install procedure, service security, and container networking details.

## Existing host / client split

The recommended first deployment is:

- Run the Python OSC controller natively on the Orange Pi host.
- Run one supported, official VRChat client on a separately qualified client environment.
- Keep the OSC controller in a normal unprivileged Linux user session.
- Use a loopback listener for a same-host client. For an Android container, bind the listener to the specific host-side bridge address and allow only the exact container source IPv4 address.
- Do not expose the listener to 0.0.0.0 or an untrusted LAN.

The controller is CPU-side UDP/Python. It does not use MI50 compute, Vulkan, ROCm, HIP, or /dev/dri. GPU acceleration is a separate question for the VRChat rendering client and any future LLM/TTS workload.

## Hardware assumptions that remain unverified

The target described in the source handoff is an Orange Pi 5 Plus (RK3588, 16 GB RAM) with an AMD Instinct MI50 (32 GB HBM2) connected over PCIe/OCuLink. The following remain hypotheses:

- Whether an official VRChat Android client runs in the actual Waydroid/Armbian build.
- Whether its OSC configuration can target the host bridge address.
- Whether the desired GPU renderer is exposed inside the Android environment.
- Any client-per-RAM/VRAM budget, concurrent client count, or LLM/TTS headroom.

Do not force Waydroid gralloc/EGL/Vulkan properties or assume a render-node number. Inspect the running host/container and measure the renderer before attempting changes. No anti-cheat bypass, APK patching, process injection, or device-identity spoofing is part of this project.

## Qualification order

1. Boot a recorded Armbian/VexRock image and capture the host preflight report.
2. Install the controller package as a user service but leave it disabled until configured.
3. Verify the official VRChat client's OSC input/output settings.
4. Prove two-way OSC routing with a single client and exact IP allowlist.
5. Run a supervised one-client movement/contact test, then a 30-minute stability test.
6. Measure CPU, RSS, temperatures, power, frame cadence and packet loss.
7. Evaluate the MI50 renderer independently, then consider additional clients.

The user-space controller deployment does not imply PCIe, AMDGPU, Vulkan, KFD/ROCm, or MI50 compute support.
