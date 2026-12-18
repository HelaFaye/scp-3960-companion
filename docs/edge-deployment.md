# Edge deployment notes: Windows, Waydroid, Orange Pi 5 Plus, and MI50

**Status: research plan only.** Nothing in this document claims that the Orange Pi 5 Plus, MI50,
Waydroid, or a multi-client setup has been qualified. Do not use the candidate settings below on a
production host without a separate backup, rollback plan, and one-client test.

## Windows desktop reference

The handoff's single-client launch example is:

\`\`\`text
--no-vr --profile=1 -screen-fullscreen 0 -screen-width 240 -screen-height 160 --fps=15 --osc=9000:127.0.0.1:9001
\`\`\`

Keep the client visible during contact/Avatar Dynamics tests. For multiple independent clients,
each process needs a distinct receiving and sending port pair, and each bot entry must map to the
correct pair. The Python config loader rejects duplicate listener and target sockets.

## Waydroid candidate

Waydroid is a container-based Android environment for GNU/Linux. Its project documentation
explains that Android applications run in a container and have access to selected host hardware:
<https://github.com/waydroid/waydroid> and <https://docs.waydro.id/>.

The supplied handoff proposed these candidate properties:

\`\`\`ini
[properties]
ro.hardware.gralloc=gbm
ro.hardware.egl=mesa
ro.hardware.vulkan=radv
gralloc.gbm.device=/dev/dri/renderD129
ro.build.tags=release-keys
ro.build.type=user
ro.debuggable=0
ro.secure=1
\`\`\`

It also proposed:

\`\`\`bash
waydroid prop set persist.waydroid.width 240
waydroid prop set persist.waydroid.height 160
sudo systemctl restart waydroid-container
\`\`\`

Treat these as hypotheses, not copy-and-run deployment instructions. First inspect the actual DRM
render nodes, Mesa driver support, Waydroid-generated properties, and the Android app's current
platform requirements. Do not assume \`renderD129\` exists or that forcing \`radv\`/Zink is correct for
the host's graphics stack. The Waydroid FAQ notes that unsupported GPU paths may fall back to
software rendering; the effective renderer must be measured, not inferred from property names.

No anti-cheat evasion, client patching, or modified APK is part of this project. Only test with an
official client build and within the platform's current rules.

## Orange Pi 5 Plus + MI50

The hardware target in the handoff is an Orange Pi 5 Plus (RK3588, 16 GB RAM) with an AMD Instinct
MI50 (32 GB HBM2). The following claims from the handoff are **not validated** and are not used as
capacity guarantees:

- 4–5 simultaneous low-resolution clients;
- approximately 1.5 GB system RAM and 700 MB VRAM per instance;
- approximately 27 GB of HBM2 remaining for a local LLM/TTS process.

Measure one client first, then increase concurrency by one at a time. Record system memory,
per-process RSS, GPU memory use, GPU utilization, CPU load per core, temperatures, power, frame
rate, OSC packet loss, and contact update cadence. LLM inference and TTS are not in the current
controller implementation and must be profiled separately from avatar rendering.

## Suggested qualification gates

1. Verify the current kernel/Mesa stack and enumerate \`/dev/dri\` devices without changing boot
   configuration.
2. Launch one official Android client in Waydroid with a known-working renderer.
3. Confirm the client's OSC ports can reach the host controller in both directions.
4. Run the controller with \`listen_host\` bound to loopback first; only then bind to a host interface
   reachable from the container and firewall it to that container.
5. Verify that losing OSC data causes immediate neutral movement commands.
6. Collect a 30-minute one-client baseline before attempting a second instance.
7. Repeat at 2, 3, and later clients only if stability, frame cadence, thermals, and memory headroom
   remain within measured limits.

The runtime intentionally binds to \`127.0.0.1\` by default. Do not bind to \`0.0.0.0\` on an untrusted
network. For container networking, use the narrowest host interface and firewall scope that works.
