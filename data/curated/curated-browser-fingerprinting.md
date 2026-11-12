# Browser fingerprinting and why clearing cookies is not enough

## The idea

Fingerprinting identifies a browser by combining many small characteristics that are individually unremarkable but together fairly distinctive. Typical inputs include screen resolution and colour depth, installed fonts, time zone and language, the user-agent string, graphics and audio rendering differences, hardware concurrency, and the set of installed plugins or available media devices.

Because the fingerprint is computed from the environment rather than stored on your device, clearing cookies does not remove it. Two visits from the same browser can be linked even in private windows if the environment looks the same.

## How it is used

Sites use fingerprints for fraud detection and bot mitigation, which can be legitimate, and for cross-site advertising and analytics, which is usually what privacy guidance focuses on. Some fingerprinting is deliberate and scripted; some is incidental, from ordinary analytics that happen to collect enough detail.

## What reduces it

- Use a browser with built-in fingerprinting resistance and keep its protections on. Some browsers randomise or generalise values such as canvas output or screen metrics.
- Reduce uniqueness: fewer extensions, standard font sets, a common window size, and a mainstream browser profile make you blend in.
- Prefer privacy-respecting browsers or hardened profiles for sensitive browsing, separate from a logged-in everyday profile.
- Block known fingerprinting scripts with a content blocker.
- Avoid combining a unique setup with persistent logins if you want sessions to be unlinkable.

## What does not work well

- Clearing cookies alone leaves the fingerprint unchanged.
- Private or incognito windows block local storage but do not change the underlying environment fingerprint.
- Deleting the user-agent string or spoofing one value can make the fingerprint more unique, not less.
- VPNs change the IP address, which is one signal, but they do not change screen, fonts or rendering.

## Practical framing

Fingerprinting turns privacy into a probability problem rather than a yes/no setting. The realistic goal is to be less distinctive and to reduce the number of parties who can run the scripts, not to become perfectly anonymous.

## Important limitations

There is no universal switch that disables all fingerprinting, and some anti-fraud systems will treat aggressive spoofing as suspicious. Behaviour-based signals and logged-in identity can still link activity even when the fingerprint is common.

Educational information only. See your browser's documentation for its current anti-fingerprinting features.
