# VexRock deployment guide (Orange Pi 5 Plus / AArch64)

**Deployment status:** native Linux user-space files and CI fixtures are being added. This is not yet qualified on an Orange Pi 5 Plus, a VexRock image, Waydroid, or a real VRChat client.

## Deployment boundary

The first target is the Python OSC controller running natively on the Armbian host as the logged-in user's systemd service.

The controller is a CPU-side UDP application. It does not use the MI50, ROCm/HIP, Vulkan, Mesa, KFD, or a DRM render node. An MI50 may be useful to a separate rendering or future inference process, but this bot controller neither requires nor tests it.

VexRock's current main branch still has the Armbian diagnostics/build foundation. The pinned image/kernel baseline and image-customization hook are being reviewed in open, stacked VexRock PRs #10 and #9. This guide installs onto an already provisioned AArch64 Armbian system; it does not depend on either PR being merged and does not claim that an image has been built.

## 1. Read-only host check

From a normal user shell in a clone of this repository:

~~~bash
scripts/check-vexrock-platform.sh
~~~

The script reports kernel and architecture, Python, systemd user-manager availability, optional DRM nodes, optional Waydroid status, and IPv4 interfaces. It does not change boot configuration, install packages, modify PCIe settings, or qualify graphics. Review and redact interface addresses before sharing its output.

Expected deployment platform: 64-bit AArch64 Armbian, Python 3.10+, and a running systemd user manager. Install the distribution's Python venv package separately when the image does not include it.

## 2. Install as a user service

Do not use sudo. The installer:

- creates a private virtual environment under the current user's home directory;
- installs this repository's Python package and its python-osc dependency;
- copies a VexRock example config only when a config does not already exist;
- installs a hardened systemd user unit and reloads the user manager;
- does **not** enable, start, restart, or grant linger to the service.

Run:

~~~bash
scripts/install-vexrock-user-service.sh
~~~

The default paths are:

- package: ~/.local/share/scp3960/venv
- config: ~/.config/scp3960/config.json
- service: ~/.config/systemd/user/scp3960.service

Review the config before starting anything. The installer preserves an existing config on subsequent runs.

Then run the synthetic check:

~~~bash
~/.local/share/scp3960/venv/bin/scp3960 --config ~/.config/scp3960/config.json --dry-run
~~~

Only after the avatar and OSC network are configured and tested should the user explicitly start it:

~~~bash
systemctl --user enable --now scp3960.service
systemctl --user status scp3960.service
journalctl --user -u scp3960.service -f
~~~

To stop it:

~~~bash
systemctl --user disable --now scp3960.service
~~~

This is a per-user service, not a root daemon. It starts when that user's systemd session is active. The installer intentionally does not enable lingering to run a user service before login.

## 3. Desktop loopback topology

For a VRChat client on the same host, keep the example config unchanged:

- controller sends input to 127.0.0.1:9000;
- controller listens for avatar output on 127.0.0.1:9001;
- only a local 127.0.0.1 source is accepted.

VRChat's desktop OSC port mapping is described in its [OSC overview](https://docs.vrchat.com/docs/osc-overview). Keep one client and the window visible for initial integration.

## 4. Waydroid container topology (not yet qualified)

Do not copy a guessed render-node or network address from the handoff. First inspect the running host and container:

~~~bash
ip -4 -brief address
ip -4 route
waydroid status
waydroid shell ip -4 -brief address
~~~

Identify these three distinct addresses from the actual running topology:

| Config field | Value to enter | Direction |
|---|---|---|
| target_host | Android/Waydroid container IPv4 | Host controller sends VRChat input to container port 9000 |
| listen_host | Host-side bridge/interface IPv4 | Controller binds here for incoming OSC on port 9001 |
| allowed_senders | Exact Android/Waydroid source IPv4 | Controller accepts OSC only from this source |

Example only (replace all addresses with values measured on the running system):

~~~json
{
  "target_host": "172.30.0.2",
  "listen_host": "172.30.0.1",
  "allowed_senders": ["172.30.0.2"],
  "vrc_in_port": 9000,
  "vrc_out_port": 9001
}
~~~

The controller rejects wildcard listener addresses, CIDRs, hostnames in listen_host, and implicit non-loopback sender access. It requires exact IPv4 sender addresses. Add a host firewall rule that also limits UDP 9001 to the Android container's exact source address. Do not expose the port to the LAN or public Internet.

The Android client must be configured to send its OSC output to the host-side bridge address and to receive the controller's OSC input on port 9000. Confirm that the actual official client build exposes those OSC settings; do not assume the desktop launch option is available on Android. No modified APK, anti-cheat bypass, or device-identity spoofing is used.

The systemd user service is installed on the host, not inside Android. The host needs an active user session for the service to run.

## 5. Avatar heartbeat requirement

The controller expects a Bool avatar output parameter named ControllerHeartbeat to alternate approximately every 0.5 seconds. See [avatar-setup.md](avatar-setup.md).

VRChat OSC avatar-parameter output is change-driven, not a guaranteed periodic retransmission of unchanged values. The heartbeat therefore detects when the avatar's output stream goes silent. The default timeout is two seconds and the controller then sends neutral movement axes.

This heartbeat is not a transport acknowledgement for each Contact parameter. If a single FollowFront/FollowLeft/FollowRight change packet (such as contact exit) is lost but heartbeat packets keep arriving, the controller cannot know that the contact value is stale. This limitation is explicit: keep movement bounded and supervised, and do not describe this controller as a safety-rated or unattended robotics control channel.

## 6. First qualification sequence

1. Run the host preflight and save the output privately.
2. Install the package and service; leave it disabled.
3. Configure ControllerHeartbeat and all Contact Receiver output parameters in the avatar.
4. Validate that the official client sends the six expected OSC output parameters.
5. Use desktop loopback first, or the exact Waydroid bridge mapping only after checking addresses.
6. Run the CLI dry-run, then one supervised live client at low speed in a controlled/private environment.
7. Verify zero-axis behavior when the heartbeat stops, when following is disabled, and on SIGTERM.
8. Test a lost contact-exit packet explicitly; document the residual latched-value risk rather than treating heartbeat as proof that each sensor event was delivered.
9. Only after a stable single-client baseline, record RSS, CPU load, temperatures, power, frame cadence, and OSC packet observations for 30 minutes.

Do not scale to multiple clients based on the original handoff's 4–5 instance or per-client memory estimates. Measure one client at a time.

## 7. What this integration does not prove

This user-space package/service does not prove:

- that VexRock currently produces a bootable image;
- that Waydroid or the official VRChat Android client works on the target kernel;
- that the renderer uses the RK3588 GPU or MI50 rather than software rendering;
- MI50 PCIe enumeration, BAR assignment, AMDGPU binding, display, Vulkan, KFD, ROCm/HIP, or compute execution;
- a particular client count, frame rate, memory budget, or thermal envelope;
- Blender model correctness, Unity import, or a published avatar.

Those are separate gates in the VexRock and companion project plans.
